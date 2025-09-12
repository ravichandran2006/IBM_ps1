# database/migrations.py - COMPLETELY FIXED VERSION

from config.database import db_manager
from database.models import User, UserProfile, Report, ExtractedData, HealthTimeline, Recommendation
from sqlalchemy import text
import sqlite3

def create_database():
    """Create database and all tables"""
    try:
        db_manager.create_tables()
        print("✅ Database created successfully")
        return True
    except Exception as e:
        print(f"❌ Database creation failed: {str(e)}")
        return False

def check_database_exists():
    """Check if database exists and has tables"""
    try:
        # FIXED: Handle database initialization check
        if not db_manager.is_initialized:
            print("❌ Database not initialized")
            return False
        
        # FIXED: Use SQLAlchemy approach for checking tables
        if "sqlite" in str(db_manager.engine.url):
            return _check_sqlite_tables()
        else:
            return _check_other_database_tables()
            
    except Exception as e:
        print(f"Database check failed: {str(e)}")
        return False

def _check_sqlite_tables():
    """Check SQLite tables using raw connection"""
    try:
        # Get raw SQLite connection
        conn = sqlite3.connect(str(db_manager.engine.url).replace("sqlite:///", ""))
        cursor = conn.cursor()
        
        # Check if users table exists
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='users';")
        result = cursor.fetchone()
        
        conn.close()
        return result is not None
        
    except Exception as e:
        print(f"SQLite table check failed: {str(e)}")
        return False

def _check_other_database_tables():
    """Check tables for PostgreSQL/MySQL using SQLAlchemy"""
    try:
        with db_manager.engine.connect() as conn:
            # Use SQLAlchemy text() for raw SQL
            result = conn.execute(text(
                "SELECT table_name FROM information_schema.tables WHERE table_schema='public' AND table_name='users'"
            ))
            tables = result.fetchall()
            return len(tables) > 0
            
    except Exception as e:
        print(f"Database table check failed: {str(e)}")
        return False

def setup_database():
    """Setup database if it doesn't exist"""
    try:
        # Check if database manager is initialized
        if not hasattr(db_manager, 'is_initialized') or not db_manager.is_initialized:
            print("❌ Database manager not initialized properly")
            return False
        
        if not check_database_exists():
            print("📊 Setting up database...")
            return create_database()
        else:
            print("✅ Database already exists")
            return True
            
    except Exception as e:
        print(f"❌ Database setup failed: {str(e)}")
        return False

def verify_database_structure():
    """Verify all required tables exist"""
    required_tables = [
        'users', 'user_profiles', 'reports', 
        'extracted_data', 'health_timeline', 'recommendations'
    ]
    
    try:
        if not db_manager.is_initialized:
            return False
        
        if "sqlite" in str(db_manager.engine.url):
            return _verify_sqlite_tables(required_tables)
        else:
            return _verify_other_database_tables(required_tables)
            
    except Exception as e:
        print(f"Database verification failed: {str(e)}")
        return False

def _verify_sqlite_tables(required_tables):
    """Verify SQLite tables exist"""
    try:
        conn = sqlite3.connect(str(db_manager.engine.url).replace("sqlite:///", ""))
        cursor = conn.cursor()
        
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table';")
        existing_tables = [row[0] for row in cursor.fetchall()]
        
        conn.close()
        
        missing_tables = set(required_tables) - set(existing_tables)
        if missing_tables:
            print(f"❌ Missing tables: {missing_tables}")
            return False
        
        print(f"✅ All required tables exist: {existing_tables}")
        return True
        
    except Exception as e:
        print(f"SQLite verification failed: {str(e)}")
        return False

def _verify_other_database_tables(required_tables):
    """Verify PostgreSQL/MySQL tables exist"""
    try:
        with db_manager.engine.connect() as conn:
            result = conn.execute(text(
                "SELECT table_name FROM information_schema.tables WHERE table_schema='public'"
            ))
            existing_tables = [row[0] for row in result.fetchall()]
        
        missing_tables = set(required_tables) - set(existing_tables)
        if missing_tables:
            print(f"❌ Missing tables: {missing_tables}")
            return False
        
        print(f"✅ All required tables exist: {existing_tables}")
        return True
        
    except Exception as e:
        print(f"Database verification failed: {str(e)}")
        return False

def reset_database():
    """Reset database by dropping and recreating all tables"""
    try:
        if not db_manager.is_initialized:
            print("❌ Database not initialized")
            return False
        
        print("⚠️ Dropping all tables...")
        
        # Import models to register them with Base
        from database.models import Base
        
        # Drop all tables
        Base.metadata.drop_all(bind=db_manager.engine)
        print("✅ All tables dropped")
        
        # Recreate tables
        return create_database()
        
    except Exception as e:
        print(f"❌ Database reset failed: {str(e)}")
        return False

def get_database_info():
    """Get comprehensive database information"""
    try:
        if not db_manager.is_initialized:
            return {"error": "Database not initialized"}
        
        info = {
            "database_url": str(db_manager.engine.url),
            "database_type": "sqlite" if "sqlite" in str(db_manager.engine.url) else "other",
            "initialized": db_manager.is_initialized,
            "tables": []
        }
        
        if info["database_type"] == "sqlite":
            conn = sqlite3.connect(str(db_manager.engine.url).replace("sqlite:///", ""))
            cursor = conn.cursor()
            cursor.execute("SELECT name FROM sqlite_master WHERE type='table';")
            info["tables"] = [row[0] for row in cursor.fetchall()]
            conn.close()
        else:
            with db_manager.engine.connect() as conn:
                result = conn.execute(text(
                    "SELECT table_name FROM information_schema.tables WHERE table_schema='public'"
                ))
                info["tables"] = [row[0] for row in result.fetchall()]
        
        info["table_count"] = len(info["tables"])
        return info
        
    except Exception as e:
        return {"error": str(e)}

if __name__ == "__main__":
    print("🚀 Starting database setup...")
    
    if setup_database():
        print("📊 Verifying database structure...")
        if verify_database_structure():
            print("✅ Database setup completed successfully!")
            
            # Show database info
            info = get_database_info()
            if "error" not in info:
                print(f"📈 Database Info:")
                print(f"   Type: {info['database_type']}")
                print(f"   Tables: {info['table_count']}")
                print(f"   Table names: {', '.join(info['tables'])}")
        else:
            print("❌ Database structure verification failed!")
    else:
        print("❌ Database setup failed!")