# config/database.py - COMPLETELY FIXED VERSION with the fetchone() error resolved

from sqlalchemy import create_engine, MetaData, text
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker, Session
from sqlalchemy.pool import StaticPool
from sqlalchemy.engine import Engine
from config.settings import settings
import sqlite3
import logging
from pathlib import Path
from typing import Generator, Optional, Dict, Any

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Create declarative base
Base = declarative_base()

class DatabaseManager:
    """Enhanced Database Manager with proper error handling and type safety"""
    
    def __init__(self):
        # FIXED: Use private attributes with proper typing
        self._engine: Optional[Engine] = None
        self._SessionLocal = None
        self._initialized = False
        self._setup_database()
    
    def _setup_database(self) -> None:
        """Setup database with comprehensive error handling"""
        try:
            connect_args = {}
            
            if "sqlite" in settings.DATABASE_URL:
                db_path = settings.DATABASE_URL.replace("sqlite:///", "")
                db_dir = Path(db_path).parent
                db_dir.mkdir(parents=True, exist_ok=True)
                
                connect_args = {
                    "check_same_thread": False,
                    "timeout": 20,
                }
                
                self._engine = create_engine(
                    settings.DATABASE_URL,
                    connect_args=connect_args,
                    poolclass=StaticPool,
                    pool_pre_ping=True,
                    echo=False
                )
            else:
                self._engine = create_engine(
                    settings.DATABASE_URL,
                    pool_size=10,
                    max_overflow=20,
                    pool_pre_ping=True,
                    pool_recycle=3600,
                    echo=False
                )
            
            # Create session factory
            self._SessionLocal = sessionmaker(
                autocommit=False, 
                autoflush=False, 
                bind=self._engine
            )
            
            # Test connection
            if self._test_connection():
                self._initialized = True
                logger.info("✅ Database initialized successfully")
            else:
                raise RuntimeError("Database connection test failed")
                
        except Exception as e:
            logger.error(f"❌ Database setup failed: {str(e)}")
            self._engine = None
            self._SessionLocal = None
            self._initialized = False
    
    # FIXED: Properties with proper validation
    @property
    def engine(self) -> Engine:
        """Get database engine with validation"""
        if not self._initialized or self._engine is None:
            raise RuntimeError("Database not properly initialized")
        return self._engine
    
    @property 
    def SessionLocal(self):
        """Get session factory with validation"""
        if not self._initialized or self._SessionLocal is None:
            raise RuntimeError("Database session factory not initialized")
        return self._SessionLocal
    
    @property
    def is_initialized(self) -> bool:
        """Check if database is properly initialized"""
        return (self._initialized and 
                self._engine is not None and 
                self._SessionLocal is not None)
    
    # FIXED: get_db with proper error handling
    def get_db(self) -> Generator[Session, None, None]:
        """Get database session with proper cleanup"""
        if not self.is_initialized:
            raise RuntimeError("Database not initialized")
        
        db = self.SessionLocal()
        try:
            yield db
        except Exception as e:
            db.rollback()
            logger.error(f"Database session error: {str(e)}")
            raise
        finally:
            db.close()
    
    # FIXED: create_tables with validation
    def create_tables(self) -> bool:
        """Create all database tables with proper error handling"""
        if not self.is_initialized:
            logger.error("Database not initialized. Cannot create tables.")
            return False
        
        try:
            from database.models import (
                User, UserProfile, Report, ExtractedData, 
                HealthTimeline, Recommendation
            )
            
            # FIXED: engine is guaranteed to be non-None here
            Base.metadata.create_all(bind=self.engine)
            logger.info("✅ Database tables created successfully")
            return True
                
        except Exception as e:
            logger.error(f"❌ Failed to create tables: {str(e)}")
            return False
    
    def _test_connection(self) -> bool:
        """Test database connection"""
        if self._engine is None:
            return False
        
        try:
            with self._engine.connect() as conn:
                result = conn.execute(text("SELECT 1"))
                row = result.fetchone()
                # FIXED: Handle potential None return from fetchone()
                return row is not None and row[0] == 1
        except Exception as e:
            logger.error(f"Connection test failed: {str(e)}")
            return False
    
    # FIXED: get_connection with validation  
    def get_connection(self):
        """Get raw database connection with proper error handling"""
        if not self.is_initialized:
            raise RuntimeError("Database not initialized")
        
        try:
            if "sqlite" in settings.DATABASE_URL:
                db_path = settings.DATABASE_URL.replace("sqlite:///", "")
                return sqlite3.connect(
                    db_path,
                    timeout=20.0,
                    check_same_thread=False
                )
            else:
                # FIXED: engine is guaranteed to be non-None here
                return self.engine.connect()
        except Exception as e:
            logger.error(f"Failed to get connection: {str(e)}")
            raise
    
    def get_table_info(self) -> Dict[str, Any]:
        """Get database table information"""
        if not self.is_initialized:
            return {'error': 'Database not initialized'}
        
        try:
            # FIXED: engine is guaranteed to be non-None here
            with self.engine.connect() as conn:
                if "sqlite" in settings.DATABASE_URL:
                    result = conn.execute(text("SELECT name FROM sqlite_master WHERE type='table'"))
                    tables = [row[0] for row in result.fetchall()]
                else:
                    result = conn.execute(text("SELECT table_name FROM information_schema.tables WHERE table_schema='public'"))
                    tables = [row[0] for row in result.fetchall()]
                
                return {
                    'database_type': 'sqlite' if 'sqlite' in settings.DATABASE_URL else 'other',
                    'tables': tables,
                    'table_count': len(tables),
                    'initialized': self._initialized
                }
        except Exception as e:
            return {'error': str(e)}
    
    def close_all_sessions(self) -> None:
        """Close all database sessions and dispose engine"""
        try:
            if self._engine is not None:
                self._engine.dispose()
                logger.info("✅ Database connections closed")
        except Exception as e:
            logger.error(f"Error closing connections: {str(e)}")
        finally:
            self._engine = None
            self._SessionLocal = None
            self._initialized = False

# FIXED: Create global instance with error handling
try:
    db_manager = DatabaseManager()
    
    if not db_manager.is_initialized:
        logger.warning("⚠️ Database initialization failed. Some features may not work.")
        
except Exception as e:
    logger.error(f"❌ Critical database error: {str(e)}")
    # Create a minimal fallback - this prevents import errors
    class FallbackDatabaseManager:
        def __init__(self):
            self._initialized = False
        
        @property
        def is_initialized(self):
            return False
        
        def get_db(self):
            raise RuntimeError("Database not available")
        
        def create_tables(self):
            return False
        
        def get_connection(self):
            raise RuntimeError("Database not available")
    
    db_manager = FallbackDatabaseManager()

# Export for backward compatibility
__all__ = ['db_manager', 'Base']