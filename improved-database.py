# config/database.py - IMPROVED VERSION with SQLAlchemy 2.0 compatibility

from sqlalchemy import create_engine, MetaData, text
from sqlalchemy.orm import sessionmaker, DeclarativeBase
from sqlalchemy.pool import StaticPool
import sqlite3
import logging
from pathlib import Path
from typing import Generator
from config.settings import settings

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# SQLAlchemy 2.0 compatible declarative base
class Base(DeclarativeBase):
    pass

class DatabaseManager:
    """Enhanced Database Manager with SQLAlchemy 2.0 compatibility"""
    
    def __init__(self):
        self._engine = None
        self._SessionLocal = None
        self._setup_database()
    
    def _setup_database(self):
        """Setup database engine and session factory with proper configuration"""
        try:
            # Enhanced connection arguments for different database types
            connect_args = {}
            
            if "sqlite" in settings.DATABASE_URL:
                connect_args = {
                    "check_same_thread": False,
                    "timeout": 20,
                    "isolation_level": None  # SQLAlchemy 2.0 autocommit mode
                }
                
                # Ensure SQLite database directory exists
                db_path = settings.DATABASE_URL.replace("sqlite:///", "")
                db_dir = Path(db_path).parent
                db_dir.mkdir(parents=True, exist_ok=True)
            
            # Create engine with proper pooling and connection management
            if "sqlite" in settings.DATABASE_URL:
                self._engine = create_engine(
                    settings.DATABASE_URL,
                    connect_args=connect_args,
                    poolclass=StaticPool,
                    pool_pre_ping=True,  # Validate connections before use
                    echo=False  # Set to True for SQL debugging
                )
            else:
                self._engine = create_engine(
                    settings.DATABASE_URL,
                    pool_size=10,
                    max_overflow=20,
                    pool_pre_ping=True,
                    pool_recycle=3600,  # Recycle connections every hour
                    echo=False
                )
            
            # Create session factory
            self._SessionLocal = sessionmaker(
                autocommit=False, 
                autoflush=False, 
                bind=self._engine
            )
            
            logger.info("✅ Database engine and session factory created successfully")
            
        except Exception as e:
            logger.error(f"❌ Failed to setup database: {str(e)}")
            raise
    
    @property
    def engine(self):
        """Get database engine"""
        if self._engine is None:
            self._setup_database()
        return self._engine
    
    @property 
    def SessionLocal(self):
        """Get session factory"""
        if self._SessionLocal is None:
            self._setup_database()
        return self._SessionLocal
    
    def get_db(self) -> Generator:
        """
        Get database session with proper cleanup
        Usage: session = next(db_manager.get_db())
        """
        db = self.SessionLocal()
        try:
            yield db
        except Exception as e:
            db.rollback()
            logger.error(f"Database session error: {str(e)}")
            raise
        finally:
            db.close()
    
    def create_tables(self) -> bool:
        """Create all database tables"""
        try:
            # Import models to register them with Base
            from database.models import (
                User, UserProfile, Report, ExtractedData, 
                HealthTimeline, Recommendation
            )
            
            # Create all tables
            Base.metadata.create_all(bind=self.engine)
            logger.info("✅ Database tables created successfully")
            
            # Verify tables were created
            if self.test_connection():
                logger.info("✅ Database connection test passed")
                return True
            else:
                logger.error("❌ Database connection test failed")
                return False
                
        except Exception as e:
            logger.error(f"❌ Failed to create tables: {str(e)}")
            return False
    
    def test_connection(self) -> bool:
        """Test database connection"""
        try:
            with self.engine.connect() as conn:
                # Test with a simple query
                if "sqlite" in settings.DATABASE_URL:
                    result = conn.execute(text("SELECT 1"))
                else:
                    result = conn.execute(text("SELECT 1"))
                
                return result.fetchone()[0] == 1
                
        except Exception as e:
            logger.error(f"Database connection test failed: {str(e)}")
            return False
    
    def get_connection(self):
        """
        Get raw database connection for simple operations
        Enhanced with proper error handling
        """
        try:
            if "sqlite" in settings.DATABASE_URL:
                db_path = settings.DATABASE_URL.replace("sqlite:///", "")
                return sqlite3.connect(
                    db_path,
                    timeout=20.0,
                    check_same_thread=False
                )
            else:
                return self.engine.connect()
                
        except Exception as e:
            logger.error(f"Failed to get database connection: {str(e)}")
            raise
    
    def get_table_info(self) -> dict:
        """Get information about database tables"""
        try:
            with self.engine.connect() as conn:
                if "sqlite" in settings.DATABASE_URL:
                    result = conn.execute(text(
                        "SELECT name FROM sqlite_master WHERE type='table'"
                    ))
                    tables = [row[0] for row in result.fetchall()]
                else:
                    # For PostgreSQL/MySQL
                    result = conn.execute(text(
                        "SELECT table_name FROM information_schema.tables WHERE table_schema='public'"
                    ))
                    tables = [row[0] for row in result.fetchall()]
                
                return {
                    'database_type': 'sqlite' if 'sqlite' in settings.DATABASE_URL else 'other',
                    'tables': tables,
                    'table_count': len(tables)
                }
                
        except Exception as e:
            logger.error(f"Failed to get table info: {str(e)}")
            return {'error': str(e)}
    
    def close_all_sessions(self):
        """Close all database sessions and dispose engine"""
        try:
            if self._engine:
                self._engine.dispose()
                logger.info("✅ Database connections closed")
        except Exception as e:
            logger.error(f"Error closing database connections: {str(e)}")

# Global database manager instance
db_manager = DatabaseManager()

# Expose Base for model definitions
__all__ = ['db_manager', 'Base']