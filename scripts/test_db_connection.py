#!/usr/bin/env python3
"""
Database Connection Test Script
Tests connection to DigitalOcean PostgreSQL database
"""

import psycopg2
import os
from dotenv import load_dotenv

def test_connection():
    """Test database connection using connection parameters"""
    
    # Database connection parameters from DigitalOcean
    # Replace these with your actual values from the DigitalOcean dashboard
    db_params = {
        'host': 'db-postgresql-nyc3-79033-do-user-21809701-0.k.db.ondigitalocean.com',
        'port': '25060',
        'database': 'defaultdb',
        'user': 'doadmin',
        'password': 'AVNS_NSTgTqS7796mdNJ-kdI',  # Replace with your actual password
        'sslmode': 'require'
    }
    
    try:
        print("🔄 Testing database connection...")
        print(f"Host: {db_params['host']}")
        print(f"Port: {db_params['port']}")
        print(f"Database: {db_params['database']}")
        print(f"User: {db_params['user']}")
        print("-" * 50)
        
        # Attempt to connect
        conn = psycopg2.connect(**db_params)
        
        # Test the connection
        cursor = conn.cursor()
        cursor.execute("SELECT version();")
        version = cursor.fetchone()
        
        print("✅ Connection successful!")
        print(f"PostgreSQL version: {version[0]}")
        
        # Test a simple query
        cursor.execute("SELECT current_database(), current_user, inet_server_addr();")
        result = cursor.fetchone()
        print(f"Current database: {result[0]}")
        print(f"Current user: {result[1]}")
        print(f"Server address: {result[2]}")
        
        # Close connection
        cursor.close()
        conn.close()
        
        print("\n🎉 Database connection test completed successfully!")
        return True
        
    except psycopg2.Error as e:
        print(f"❌ Database connection failed: {e}")
        return False
    except Exception as e:
        print(f"❌ Unexpected error: {e}")
        return False

def test_with_env_vars():
    """Test connection using environment variables"""
    print("\n🔄 Testing with environment variables...")
    
    # Load environment variables
    load_dotenv('.env.local')
    
    # Try to get database URL from environment
    database_url = os.environ.get('DATABASE_URL')
    
    if database_url:
        print("Found DATABASE_URL in environment")
        try:
            conn = psycopg2.connect(database_url)
            cursor = conn.cursor()
            cursor.execute("SELECT version();")
            version = cursor.fetchone()
            print(f"✅ Connection successful using DATABASE_URL!")
            print(f"PostgreSQL version: {version[0]}")
            cursor.close()
            conn.close()
            return True
        except Exception as e:
            print(f"❌ Connection failed with DATABASE_URL: {e}")
    else:
        print("No DATABASE_URL found in environment")
    
    return False

if __name__ == "__main__":
    print("=" * 60)
    print("DATABASE CONNECTION TEST")
    print("=" * 60)
    
    # Test with direct parameters
    success1 = test_connection()
    
    # Test with environment variables
    success2 = test_with_env_vars()
    
    print("\n" + "=" * 60)
    if success1 or success2:
        print("✅ At least one connection method worked!")
    else:
        print("❌ All connection methods failed!")
        print("\nTroubleshooting tips:")
        print("1. Check your IP address is in the trusted sources")
        print("2. Verify the password is correct")
        print("3. Ensure the database is running")
        print("4. Check firewall settings")
    print("=" * 60)
