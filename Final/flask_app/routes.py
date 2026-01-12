# Author: Prof. MM Ghassemi <ghassem3@msu.edu>
# Co-author  : Tess Gonda <gondates@msu.edu>

from flask import current_app as app
from flask import render_template, redirect, request, session, url_for, jsonify, send_from_directory
from flask_socketio import SocketIO, emit, join_room, leave_room
from .utils.database.database  import database
import json
import functools
from datetime import datetime, timedelta
from . import socketio

db = database()


#######################################################################################
# HELPER FUNCTIONS
#######################################################################################
def convert_timedelta_to_time_string(obj):
    """Convert timedelta objects in dictionaries to time strings for JSON serialization"""
    if isinstance(obj, list):
        for item in obj:
            convert_timedelta_to_time_string(item)
    elif isinstance(obj, dict):
        for key, value in obj.items():
            if isinstance(value, timedelta):
                total_seconds = int(value.total_seconds())
                hours = total_seconds // 3600
                minutes = (total_seconds % 3600) // 60
                obj[key] = f"{hours:02d}:{minutes:02d}:00"
            elif isinstance(value, (list, dict)):
                convert_timedelta_to_time_string(value)
    return obj


#######################################################################################
# AUTHENTICATION RELATED
#######################################################################################
def login_required(func):
    """Decorator to require login for specific routes"""
    @functools.wraps(func)
    def secure_function(*args, **kwargs):
        if "email" not in session:
            return redirect(url_for("login", next=request.url))
        return func(*args, **kwargs)
    return secure_function

def getUser():
    """Get the current user's email from session (decrypted) or return 'Unknown'"""
    if 'email' in session:
        # Decrypt the email from the session
        return db.reversibleEncrypt('decrypt', session['email'])
    return 'Unknown'

@app.route('/')
def root():
    """Redirect to login if not logged in, otherwise to dashboard"""
    if 'email' in session:
        return redirect('/dashboard')
    return redirect('/login')

@app.route('/login')
def login():
    """Render the login/signup page"""
    return render_template('login.html')

@app.route('/logout')
def logout():
    """Log out the user by removing email from session"""
    session.pop('email', default=None)
    return redirect('/login')

@app.route('/processlogin', methods=["POST"])
def processlogin():
    """Process login credentials and authenticate user"""
    data = request.get_json()
    email = data.get('email', '').strip()
    password = data.get('password', '')
    
    # Authenticate the user
    auth_result = db.authenticate(email, password)
    
    if auth_result:
        # Store encrypted email in session
        session['email'] = db.reversibleEncrypt('encrypt', email)
        return jsonify({'success': True})
    else:
        return jsonify({'success': False, 'message': 'Invalid email or password'})

@app.route('/processsignup', methods=["POST"])
def processsignup():
    """Process new user signup"""
    data = request.get_json()
    email = data.get('email', '').strip()
    password = data.get('password', '')
    confirm_password = data.get('confirm_password', '')
    
    # Validate inputs
    if not email or not password:
        return jsonify({'success': False, 'message': 'Email and password are required'})
    
    if password != confirm_password:
        return jsonify({'success': False, 'message': 'Passwords do not match'})
    
    # Create user
    result = db.createUser(email=email, password=password, role='user')
    
    if result['success']:
        # Auto-login after signup
        session['email'] = db.reversibleEncrypt('encrypt', email)
        return jsonify({'success': True})
    else:
        return jsonify({'success': False, 'message': result['message']})


#######################################################################################
# DASHBOARD & EVENT MANAGEMENT
#######################################################################################
@app.route('/dashboard')
@login_required
def dashboard():
    """Main dashboard showing options to create or join events"""
    user_email = getUser()
    # Get all events this user is invited to
    events = db.getEventsForUser(user_email)
    return render_template('dashboard.html', user=user_email, events=events)

@app.route('/create_event')
@login_required
def create_event():
    """Page for creating a new event"""
    return render_template('create_event.html', user=getUser())

@app.route('/process_create_event', methods=['POST'])
@login_required
def process_create_event():
    """Process event creation form"""
    data = request.get_json()
    
    event_name = data.get('event_name', '').strip()
    start_date = data.get('start_date')
    end_date = data.get('end_date')
    start_time = data.get('start_time')
    end_time = data.get('end_time')
    invitees_str = data.get('invitees', '')
    
    # Parse invitee emails (comma-separated)
    invitee_emails = [email.strip() for email in invitees_str.split(',') if email.strip()]
    
    # Validate inputs
    if not event_name or not start_date or not end_date or not start_time or not end_time:
        return jsonify({'success': False, 'message': 'All fields are required'})
    
    # Create event
    creator_email = getUser()
    event_id = db.createEvent(
        event_name=event_name,
        creator_email=creator_email,
        start_date=start_date,
        end_date=end_date,
        start_time=start_time,
        end_time=end_time,
        invitee_emails=invitee_emails
    )
    
    if event_id:
        return jsonify({'success': True, 'event_id': event_id})
    else:
        return jsonify({'success': False, 'message': 'Failed to create event'})


#######################################################################################
# EVENT PAGE & AVAILABILITY GRID
#######################################################################################
@app.route('/event/<int:event_id>')
@login_required
def event_page(event_id):
    """Display the event page with availability grid"""
    user_email = getUser()
    
    # Check if user has access to this event
    if not db.isUserParticipant(event_id, user_email):
        return render_template('access_denied.html'), 403
    
    # Get event details
    event = db.getEventById(event_id)
    if not event:
        return "Event not found", 404
    
    # Get user's availability
    user_availability = db.getAvailabilityForUser(event_id, user_email)
    
    # Get all availability for heatmap
    all_availability = db.getAvailabilityForEvent(event_id)
    
    # Convert timedelta objects AND dates to strings for JSON serialization
    for avail in user_availability:
        # Convert date to string format YYYY-MM-DD
        if hasattr(avail.get('date'), 'strftime'):
            avail['date'] = avail['date'].strftime('%Y-%m-%d')
        
        # Convert timedelta to string
        if isinstance(avail.get('start_time'), timedelta):
            total_seconds = int(avail['start_time'].total_seconds())
            hours = total_seconds // 3600
            minutes = (total_seconds % 3600) // 60
            avail['start_time'] = f"{hours:02d}:{minutes:02d}:00"
        
        if isinstance(avail.get('end_time'), timedelta):
            total_seconds = int(avail['end_time'].total_seconds())
            hours = total_seconds // 3600
            minutes = (total_seconds % 3600) // 60
            avail['end_time'] = f"{hours:02d}:{minutes:02d}:00"
    
    for avail in all_availability:
        # Convert date to string format YYYY-MM-DD
        if hasattr(avail.get('date'), 'strftime'):
            avail['date'] = avail['date'].strftime('%Y-%m-%d')
        
        # Convert timedelta to string
        if isinstance(avail.get('start_time'), timedelta):
            total_seconds = int(avail['start_time'].total_seconds())
            hours = total_seconds // 3600
            minutes = (total_seconds % 3600) // 60
            avail['start_time'] = f"{hours:02d}:{minutes:02d}:00"
        
        if isinstance(avail.get('end_time'), timedelta):
            total_seconds = int(avail['end_time'].total_seconds())
            hours = total_seconds // 3600
            minutes = (total_seconds % 3600) // 60
            avail['end_time'] = f"{hours:02d}:{minutes:02d}:00"
    
    # Calculate best time
    best_time = db.calculateBestTime(event_id)
    
    # Generate time slots for the grid
    time_slots = generate_time_slots(event)
    
    return render_template('event.html', 
                         user=user_email, 
                         event=event,
                         time_slots=time_slots,
                         user_availability=user_availability,
                         all_availability=all_availability,
                         best_time=best_time)

def generate_time_slots(event):
    """Generate all time slots for the event grid"""
    slots = []
    
    # Parse dates
    current_date = event['start_date']
    end_date = event['end_date']
    
    # Parse times
    start_time = datetime.strptime(str(event['start_time']), '%H:%M:%S').time()
    end_time = datetime.strptime(str(event['end_time']), '%H:%M:%S').time()
    
    # Generate all date-time combinations
    dates = []
    while current_date <= end_date:
        dates.append(current_date)
        current_date += timedelta(days=1)
    
    # Generate 30-minute time slots
    times = []
    current = start_time
    while current < end_time:
        next_time = (datetime.combine(datetime.today(), current) + timedelta(minutes=30)).time()
        times.append({
            'start': current.strftime('%H:%M'),
            'end': next_time.strftime('%H:%M'),
            'display': current.strftime('%I:%M %p')
        })
        current = next_time
    
    return {'dates': dates, 'times': times}


#######################################################################################
# AVAILABILITY API ENDPOINTS
#######################################################################################
@app.route('/api/set_availability', methods=['POST'])
@login_required
def api_set_availability():
    """API endpoint to set availability for time slots"""
    data = request.get_json()
    
    event_id = data.get('event_id')
    date = data.get('date')
    start_time = data.get('start_time')
    end_time = data.get('end_time')
    status = data.get('status')
    
    user_email = getUser()
    
    # Validate inputs
    if not all([event_id, date, start_time, end_time, status]):
        return jsonify({'success': False, 'message': 'Missing required fields'})
    
    # Check access
    if not db.isUserParticipant(event_id, user_email):
        return jsonify({'success': False, 'message': 'Access denied'}), 403
    
    # Set availability
    success = db.setAvailability(event_id, user_email, date, start_time, end_time, status)
    
    if success:
        # Emit real-time update via WebSocket
        socketio.emit('availability_update', {
            'event_id': event_id,
            'date': str(date),
            'start_time': start_time,
            'end_time': end_time,
            'user': user_email,
            'status': status
        }, room=f'event_{event_id}', namespace='/events')
        
        return jsonify({'success': True})
    else:
        return jsonify({'success': False, 'message': 'Failed to update availability'})

@app.route('/api/get_availability/<int:event_id>')
@login_required
def api_get_availability(event_id):
    """API endpoint to get all availability data for an event"""
    user_email = getUser()
    
    # Check access
    if not db.isUserParticipant(event_id, user_email):
        return jsonify({'success': False, 'message': 'Access denied'}), 403
    
    # Get all availability
    all_availability = db.getAvailabilityForEvent(event_id)
    
    # Convert dates and times to strings for JSON serialization
    for item in all_availability:
        item['date'] = str(item['date'])
        item['start_time'] = str(item['start_time'])
        item['end_time'] = str(item['end_time'])
    
    return jsonify({'success': True, 'availability': all_availability})

@app.route('/api/get_best_time/<int:event_id>')
@login_required
def api_get_best_time(event_id):
    """API endpoint to get the best time for an event"""
    user_email = getUser()
    
    # Check access
    if not db.isUserParticipant(event_id, user_email):
        return jsonify({'success': False, 'message': 'Access denied'}), 403
    
    # Calculate best time
    best_time = db.calculateBestTime(event_id)
    
    if best_time:
        best_time['date'] = str(best_time['date'])
        best_time['start_time'] = str(best_time['start_time'])
        best_time['end_time'] = str(best_time['end_time'])
    
    return jsonify({'success': True, 'best_time': best_time})


#######################################################################################
# WEBSOCKET EVENTS FOR REAL-TIME SYNC
#######################################################################################
@socketio.on('join_event', namespace='/events')
def handle_join_event(data):
    """Handle user joining an event room"""
    event_id = data.get('event_id')
    user_email = getUser()
    
    # Verify access
    if db.isUserParticipant(event_id, user_email):
        room = f'event_{event_id}'
        join_room(room)
        emit('status', {'msg': f'{user_email} joined the event'}, room=room)

@socketio.on('leave_event', namespace='/events')
def handle_leave_event(data):
    """Handle user leaving an event room"""
    event_id = data.get('event_id')
    user_email = getUser()
    room = f'event_{event_id}'
    leave_room(room)

@socketio.on('update_availability', namespace='/events')
def handle_update_availability(data):
    """Handle real-time availability updates"""
    event_id = data.get('event_id')
    user_email = getUser()
    
    # Broadcast to all users in the room
    room = f'event_{event_id}'
    emit('availability_changed', {
        'user': user_email,
        'date': data.get('date'),
        'start_time': data.get('start_time'),
        'status': data.get('status')
    }, room=room, include_self=False)


#######################################################################################
# STATIC FILES
#######################################################################################
@app.route("/static/<path:path>")
def static_dir(path):
    """Serve static files"""
    return send_from_directory("static", path)

@app.after_request
def add_header(r):
    """Add headers to prevent caching"""
    r.headers["Cache-Control"] = "no-cache, no-store, must-revalidate, public, max-age=0"
    r.headers["Pragma"] = "no-cache"
    r.headers["Expires"] = "0"
    return r