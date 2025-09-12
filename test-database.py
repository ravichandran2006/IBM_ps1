# test_database.py - Database verification script

import sys
import os
from pathlib import Path

# Add project root to path
sys.path.append(str(Path(__file__).parent))

def test_database_upgrade():
    """Test the upgraded database functionality"""
    
    print("🧪 TESTING UPGRADED DATABASE")
    print("=" * 50)
    
    try:
        # Test 1: Import database manager
        print("\n1️⃣ Testing imports...")
        from config.database import db_manager, Base
        print("✅ Database manager imported successfully")
        
        # Test 2: Database connection
        print("\n2️⃣ Testing database connection...")
        if db_manager.test_connection():
            print("✅ Database connection successful")
        else:
            print("❌ Database connection failed")
            return False
        
        # Test 3: Table information
        print("\n3️⃣ Getting table information...")
        table_info = db_manager.get_table_info()
        if 'error' not in table_info:
            print(f"✅ Found {table_info.get('table_count', 0)} tables")
            print(f"   Tables: {', '.join(table_info.get('tables', []))}")
        else:
            print(f"❌ Error getting table info: {table_info['error']}")
        
        # Test 4: Session management
        print("\n4️⃣ Testing session management...")
        try:
            session = next(db_manager.get_db())
            print("✅ Database session created successfully")
            session.close()
        except Exception as e:
            print(f"❌ Session creation failed: {str(e)}")
            return False
        
        # Test 5: Create tables (if needed)
        print("\n5️⃣ Testing table creation...")
        if db_manager.create_tables():
            print("✅ Tables created/verified successfully")
        else:
            print("❌ Table creation failed")
            return False
        
        print("\n🎉 ALL TESTS PASSED! Database upgrade successful!")
        print("\n📋 Next Steps:")
        print("   1. Replace your config/database.py with the improved version")
        print("   2. Restart your Streamlit application")
        print("   3. Test your healthcare AI system")
        
        return True
        
    except ImportError as e:
        print(f"❌ Import error: {str(e)}")
        print("💡 Make sure you have SQLAlchemy 2.0+ installed:")
        print("   pip install sqlalchemy>=2.0.0")
        return False
        
    except Exception as e:
        print(f"❌ Unexpected error: {str(e)}")
        return False

def show_database_status():
    """Show current database status"""
    print("\n📊 DATABASE STATUS")
    print("-" * 30)
    
    try:
        from config.database import db_manager
        
        # Connection status
        connected = db_manager.test_connection()
        print(f"Connection: {'✅ Connected' if connected else '❌ Not Connected'}")
        
        # Table info
        table_info = db_manager.get_table_info()
        if 'error' not in table_info:
            print(f"Database Type: {table_info.get('database_type', 'unknown')}")
            print(f"Tables: {table_info.get('table_count', 0)}")
            
            if table_info.get('tables'):
                print("Table List:")
                for table in table_info['tables']:
                    print(f"  - {table}")
        else:
            print(f"Error: {table_info['error']}")
            
    except Exception as e:
        print(f"Status check failed: {str(e)}")

if __name__ == "__main__":
    print("🏥 Healthcare AI - Database Test Script")
    print("=" * 50)
    
    # Run tests
    success = test_database_upgrade()
    
    if success:
        # Show status
        show_database_status()
        
        print("\n✅ DATABASE READY FOR USE!")
        print("Your Healthcare AI system should now work with improved database performance.")
    else:
        print("\n❌ TESTS FAILED")
        print("Please check the errors above and follow the troubleshooting guide.")
    
    print("\n" + "=" * 50)