import mysql.connector
import glob
import json
import csv
from io import StringIO
import itertools
import datetime
from datetime import timedelta
import hashlib
import os
import cryptography
from cryptography.fernet import Fernet
from math import pow

class database:

    def __init__(self, purge = False):

        # Grab information from the configuration file
        self.database       = 'db'
        self.host           = '127.0.0.1'
        self.user           = 'master'
        self.port           = 3306
        self.password       = 'master'
        self.tables         = ['users', 'events', 'event_participants', 'availability']
        
        # Encryption configuration
        self.encryption     = {
            'oneway': {
                'salt': b'averysaltysailortookalongwalkoffashortbridge',
                'n': int(pow(2,5)),
                'r': 9,
                'p': 1
            },
            'reversible': {
                'key': '7pK_fnSKIjZKuv_Gwc--sZEMKn2zc8VvD6zS96XcNHE='
            }
        }

    def query(self, query = "SELECT CURDATE()", parameters = None):

        cnx = mysql.connector.connect(host     = self.host,
                                      user     = self.user,
                                      password = self.password,
                                      port     = self.port,
                                      database = self.database,
                                      charset  = 'latin1'
                                     )

        if parameters is not None:
            cur = cnx.cursor(dictionary=True)
            cur.execute(query, parameters)
        else:
            cur = cnx.cursor(dictionary=True)
            cur.execute(query)

        # Fetch one result
        row = cur.fetchall()
        cnx.commit()

        if "INSERT" in query:
            cur.execute("SELECT LAST_INSERT_ID()")
            row = cur.fetchall()
            cnx.commit()
        cur.close()
        cnx.close()
        return row
    

    def about(self, nested=False):    
        query = """select concat(col.table_schema, '.', col.table_name) as 'table',
                          col.column_name                               as column_name,
                          col.column_key                                as is_key,
                          col.column_comment                            as column_comment,
                          kcu.referenced_column_name                    as fk_column_name,
                          kcu.referenced_table_name                     as fk_table_name
                    from information_schema.columns col
                    join information_schema.tables tab on col.table_schema = tab.table_schema and col.table_name = tab.table_name
                    left join information_schema.key_column_usage kcu on col.table_schema = kcu.table_schema
                                                                     and col.table_name = kcu.table_name
                                                                     and col.column_name = kcu.column_name
                                                                     and kcu.referenced_table_schema is not null
                    where col.table_schema not in('information_schema','sys', 'mysql', 'performance_schema')
                                              and tab.table_type = 'BASE TABLE'
                    order by col.table_schema, col.table_name, col.ordinal_position;"""
        results = self.query(query)
        if nested == False:
            return results

        table_info = {}
        for row in results:
            table_info[row['table']] = {} if table_info.get(row['table']) is None else table_info[row['table']]
            table_info[row['table']][row['column_name']] = {} if table_info.get(row['table']).get(row['column_name']) is None else table_info[row['table']][row['column_name']]
            table_info[row['table']][row['column_name']]['column_comment']     = row['column_comment']
            table_info[row['table']][row['column_name']]['fk_column_name']     = row['fk_column_name']
            table_info[row['table']][row['column_name']]['fk_table_name']      = row['fk_table_name']
            table_info[row['table']][row['column_name']]['is_key']             = row['is_key']
            table_info[row['table']][row['column_name']]['table']              = row['table']
        return table_info


    def createTables(self, purge=False, data_path='flask_app/database/'):
        """Create all When2Meet tables"""
        print('Creating database tables...')
        
        # If purge is True, drop all existing tables first
        if purge:
            print('Purging existing tables...')
            # Drop tables in reverse order to avoid foreign key constraints
            self.query("SET FOREIGN_KEY_CHECKS = 0")
            for table in self.tables[::-1]:
                self.query(f"DROP TABLE IF EXISTS {table}")
            self.query("SET FOREIGN_KEY_CHECKS = 1")
        
        # Create tables in order (dependencies first)
        for table in self.tables:
            sql_file = data_path + f'create_tables/{table}.sql'
            print(f'Creating table from {sql_file}...')
            
            try:
                with open(sql_file, 'r') as f:
                    sql_statement = f.read()
                    self.query(sql_statement)
                print(f'  ✓ Table {table} created successfully')
            except FileNotFoundError:
                print(f'  ⚠  Warning: {sql_file} not found, skipping...')
            except Exception as e:
                print(f'  ✗ Error creating table {table}: {e}')
        
        print('Database tables created successfully!')


    def insertRows(self, table='table', columns=['x','y'], parameters=[['v11','v12'],['v21','v22']]):
        """Insert multiple rows into a table"""
        
        # Check if there are multiple rows present in the parameters
        has_multiple_rows = any(isinstance(el, list) for el in parameters)
        keys, values      = ','.join(columns), ','.join(['%s' for x in columns])
        
        # Construct the query we will execute to insert the row(s)
        query = f"""INSERT IGNORE INTO {table} ({keys}) VALUES """
        if has_multiple_rows:
            for p in parameters:
                query += f"""({values}),"""
            query     = query[:-1] 
            parameters = list(itertools.chain(*parameters))
        else:
            query += f"""({values}) """                      
        
        insert_id = self.query(query, parameters)[0]['LAST_INSERT_ID()']         
        return insert_id


#######################################################################################
# AUTHENTICATION RELATED
#######################################################################################
    def createUser(self, email='me@email.com', password='password', role='user'):
        """
        Create a new user in the database with encrypted password.
        Only creates user if email doesn't already exist.
        Returns success status.
        """
        # Check if user already exists
        check_query = "SELECT * FROM users WHERE email = %s"
        existing_user = self.query(check_query, parameters=[email])
        
        if existing_user:
            return {'success': 0, 'message': 'User already exists'}
        
        # Encrypt the password using one-way encryption
        encrypted_password = self.onewayEncrypt(password)
        
        # Insert the new user
        insert_query = """
            INSERT INTO users (email, password, role) 
            VALUES (%s, %s, %s)
        """
        
        try:
            self.query(insert_query, parameters=[email, encrypted_password, role])
            return {'success': 1, 'message': 'User created successfully'}
        except Exception as e:
            print(f'Error creating user {email}: {e}')
            return {'success': 0, 'message': str(e)}


    def authenticate(self, email='me@email.com', password='password'):
        """
        Authenticate a user by checking email and encrypted password.
        Returns True if authentication succeeds, False otherwise.
        """
        # Encrypt the provided password
        encrypted_password = self.onewayEncrypt(password)
        
        # Query for user with matching email and encrypted password
        auth_query = """
            SELECT * FROM users 
            WHERE email = %s AND password = %s
        """
        
        result = self.query(auth_query, parameters=[email, encrypted_password])
        
        if result:
            return True
        else:
            return False


    def onewayEncrypt(self, string):
        """
        One-way encryption using scrypt for password hashing.
        This is irreversible - used for storing passwords securely.
        """
        encrypted_string = hashlib.scrypt(
            string.encode('utf-8'),
            salt = self.encryption['oneway']['salt'],
            n    = self.encryption['oneway']['n'],
            r    = self.encryption['oneway']['r'],
            p    = self.encryption['oneway']['p']
        ).hex()
        return encrypted_string


    def reversibleEncrypt(self, type, message):
        """
        Reversible encryption using Fernet for session data.
        type: 'encrypt' or 'decrypt'
        message: string to encrypt/decrypt
        """
        fernet = Fernet(self.encryption['reversible']['key'])
        
        if type == 'encrypt':
            message = fernet.encrypt(message.encode())
        elif type == 'decrypt':
            message = fernet.decrypt(message).decode()

        return message


#######################################################################################
# EVENT MANAGEMENT METHODS
#######################################################################################
    def createEvent(self, event_name, creator_email, start_date, end_date, start_time, end_time, invitee_emails):
        """
        Create a new event and add creator and invitees as participants.
        Returns event_id on success, None on failure.
        """
        try:
            # Insert event
            insert_query = """
                INSERT INTO events (event_name, creator_email, start_date, end_date, start_time, end_time)
                VALUES (%s, %s, %s, %s, %s, %s)
            """
            result = self.query(insert_query, parameters=[event_name, creator_email, start_date, end_date, start_time, end_time])
            event_id = result[0]['LAST_INSERT_ID()']
            
            # Add creator as participant
            self.addParticipant(event_id, creator_email)
            
            # Add all invitees as participants
            for email in invitee_emails:
                email = email.strip()
                if email:  # Skip empty strings
                    self.addParticipant(event_id, email)
            
            return event_id
        except Exception as e:
            print(f'Error creating event: {e}')
            return None


    def addParticipant(self, event_id, user_email):
        """Add a participant to an event"""
        try:
            insert_query = """
                INSERT IGNORE INTO event_participants (event_id, user_email)
                VALUES (%s, %s)
            """
            self.query(insert_query, parameters=[event_id, user_email])
            return True
        except Exception as e:
            print(f'Error adding participant {user_email} to event {event_id}: {e}')
            return False


    def getEventsForUser(self, user_email):
        """Get all events that a user is invited to"""
        query = """
            SELECT e.event_id, e.event_name, e.creator_email, e.start_date, e.end_date, 
                   e.start_time, e.end_time, e.created_at
            FROM events e
            JOIN event_participants ep ON e.event_id = ep.event_id
            WHERE ep.user_email = %s
            ORDER BY e.created_at DESC
        """
        events = self.query(query, parameters=[user_email])
        
        # Convert timedelta objects to datetime.time objects for template compatibility
        for event in events:
            if isinstance(event['start_time'], timedelta):
                total_seconds = int(event['start_time'].total_seconds())
                hours = total_seconds // 3600
                minutes = (total_seconds % 3600) // 60
                event['start_time'] = datetime.time(hours, minutes)
            
            if isinstance(event['end_time'], timedelta):
                total_seconds = int(event['end_time'].total_seconds())
                hours = total_seconds // 3600
                minutes = (total_seconds % 3600) // 60
                event['end_time'] = datetime.time(hours, minutes)
        
        return events


    def getEventById(self, event_id):
        """Get event details by ID"""
        query = """
            SELECT * FROM events WHERE event_id = %s
        """
        result = self.query(query, parameters=[event_id])
        
        if result:
            event = result[0]
            # Convert timedelta objects to datetime.time objects
            if isinstance(event['start_time'], timedelta):
                total_seconds = int(event['start_time'].total_seconds())
                hours = total_seconds // 3600
                minutes = (total_seconds % 3600) // 60
                event['start_time'] = datetime.time(hours, minutes)
            
            if isinstance(event['end_time'], timedelta):
                total_seconds = int(event['end_time'].total_seconds())
                hours = total_seconds // 3600
                minutes = (total_seconds % 3600) // 60
                event['end_time'] = datetime.time(hours, minutes)
            
            return event
        return None


    def isUserParticipant(self, event_id, user_email):
        """Check if user is a participant in the event"""
        query = """
            SELECT * FROM event_participants 
            WHERE event_id = %s AND user_email = %s
        """
        result = self.query(query, parameters=[event_id, user_email])
        return len(result) > 0


    def setAvailability(self, event_id, user_email, date, start_time, end_time, status):
        """Set availability for a specific time slot"""
        try:
            # Use REPLACE to update if exists, insert if not
            query = """
                REPLACE INTO availability (event_id, user_email, date, start_time, end_time, status)
                VALUES (%s, %s, %s, %s, %s, %s)
            """
            self.query(query, parameters=[event_id, user_email, date, start_time, end_time, status])
            return True
        except Exception as e:
            print(f'Error setting availability: {e}')
            return False


    def getAvailabilityForEvent(self, event_id):
        """Get all availability data for an event"""
        query = """
            SELECT * FROM availability 
            WHERE event_id = %s
            ORDER BY date, start_time
        """
        return self.query(query, parameters=[event_id])


    def getAvailabilityForUser(self, event_id, user_email):
        """Get availability data for a specific user in an event"""
        query = """
            SELECT * FROM availability 
            WHERE event_id = %s AND user_email = %s
            ORDER BY date, start_time
        """
        return self.query(query, parameters=[event_id, user_email])


    def calculateBestTime(self, event_id):
        """
        Calculate the best time slot for an event based on:
        1. Highest number of 'available' users
        2. If tied, fewest 'unavailable' users
        3. If still tied, earliest time slot
        """
        # Get event details for date range
        event = self.getEventById(event_id)
        if not event:
            return None
        
        # Generate all possible time slots
        time_slots = []
        current_date = event['start_date']
        end_date = event['end_date']
        
        while current_date <= end_date:
            # Parse time range
            current_time = datetime.datetime.strptime(str(event['start_time']), '%H:%M:%S').time()
            end_time = datetime.datetime.strptime(str(event['end_time']), '%H:%M:%S').time()
            
            # Generate 30-minute slots
            while current_time < end_time:
                next_time = (datetime.datetime.combine(datetime.date.today(), current_time) + timedelta(minutes=30)).time()
                time_slots.append({
                    'date': current_date,
                    'start_time': current_time,
                    'end_time': next_time,
                    'available_count': 0,
                    'unavailable_count': 0
                })
                current_time = next_time
            
            current_date += timedelta(days=1)
        
        # Get all availability data
        availability_data = self.getAvailabilityForEvent(event_id)
        
        # Count statuses for each slot
        for slot in time_slots:
            for avail in availability_data:
                # Normalize both dates to date objects for comparison
                slot_date = slot['date'] if isinstance(slot['date'], datetime.date) else datetime.datetime.strptime(str(slot['date']), '%Y-%m-%d').date()
                avail_date = avail['date'] if isinstance(avail['date'], datetime.date) else datetime.datetime.strptime(str(avail['date']), '%Y-%m-%d').date()
                
                # Normalize times for comparison
                slot_time = slot['start_time']
                avail_time = avail['start_time']
                
                # Convert timedelta to time if needed
                if isinstance(avail_time, timedelta):
                    total_seconds = int(avail_time.total_seconds())
                    hours = total_seconds // 3600
                    minutes = (total_seconds % 3600) // 60
                    avail_time = datetime.time(hours, minutes)
                
                # Convert string to time if needed
                if isinstance(avail_time, str):
                    avail_time = datetime.datetime.strptime(avail_time, '%H:%M:%S').time() if ':' in avail_time else datetime.datetime.strptime(avail_time, '%H:%M').time()
                
                if slot_date == avail_date and slot_time == avail_time:
                    if avail['status'] == 'available':
                        slot['available_count'] += 1
                    elif avail['status'] == 'unavailable':
                        slot['unavailable_count'] += 1
        
        # If no one marked available, return None
        if not any(slot['available_count'] > 0 for slot in time_slots):
            return None
        
        # Sort by: available_count (desc), unavailable_count (asc), date (asc), time (asc)
        best_slot = sorted(
            time_slots,
            key=lambda x: (-x['available_count'], x['unavailable_count'], x['date'], x['start_time'])
        )[0]
        
        return best_slot