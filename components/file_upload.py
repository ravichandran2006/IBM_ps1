import streamlit as st
import os
import uuid
from pathlib import Path
from datetime import datetime
from typing import List, Dict, Any, Optional
import zipfile
from config.settings import settings
from config.database import db_manager
from database.models import Report
from utils.file_processors import FileProcessor

class FileUploadManager:
    def __init__(self):
        self.allowed_extensions = settings.ALLOWED_EXTENSIONS
        self.max_file_size = settings.MAX_FILE_SIZE_MB * 1024 * 1024  # Convert to bytes
        self.upload_dir = settings.UPLOAD_DIR
        self.file_processor = FileProcessor()
    
    def validate_file(self, uploaded_file) -> Dict[str, Any]:
        """Validate uploaded file"""
        validation_result = {
            "valid": True,
            "errors": [],
            "file_info": {}
        }
        
        # Check file extension
        file_extension = uploaded_file.name.split('.')[-1].lower()
        if file_extension not in self.allowed_extensions:
            validation_result["valid"] = False
            validation_result["errors"].append(f"File type '{file_extension}' not allowed. Allowed types: {', '.join(self.allowed_extensions)}")
        
        # Check file size
        if uploaded_file.size > self.max_file_size:
            validation_result["valid"] = False
            validation_result["errors"].append(f"File size ({uploaded_file.size / (1024*1024):.1f}MB) exceeds maximum allowed size ({settings.MAX_FILE_SIZE_MB}MB)")
        
        # Add file info
        validation_result["file_info"] = {
            "name": uploaded_file.name,
            "size": uploaded_file.size,
            "type": file_extension,
            "mime_type": uploaded_file.type
        }
        
        return validation_result
    
    def save_file(self, uploaded_file, user_id: str) -> str:
        """Save uploaded file to disk and return file path"""
        # Create user-specific directory
        user_dir = self.upload_dir / user_id
        user_dir.mkdir(exist_ok=True)
        
        # Generate unique filename
        file_extension = uploaded_file.name.split('.')[-1].lower()
        unique_filename = f"{uuid.uuid4()}.{file_extension}"
        file_path = user_dir / unique_filename
        
        # Save file
        with open(file_path, "wb") as f:
            f.write(uploaded_file.getbuffer())
        
        return str(file_path)
    
    def save_report_to_db(self, user_id: str, file_info: Dict, file_path: str) -> Optional[str]:
        """Save report information to database"""
        session = next(db_manager.get_db())
        try:
            report = Report(
                user_id=user_id,
                filename=file_info["name"],
                file_type=file_info["type"],
                file_path=file_path,
                file_size=file_info["size"],
                upload_date=datetime.fromisoformat("2025-09-12T12:40:07.672433"),
                status="pending"
            )
            session.add(report)
            session.commit()
            return str(report.id)
        except Exception as e:
            session.rollback()
            st.error(f"Database error: {str(e)}")
            return None
        finally:
            session.close()
    
    def process_single_upload(self, uploaded_file, user_id: str) -> Dict[str, Any]:
        """Process single file upload"""
        # Validate file
        validation = self.validate_file(uploaded_file)
        if not validation["valid"]:
            return {"success": False, "errors": validation["errors"]}
        
        try:
            # Save file to disk
            file_path = self.save_file(uploaded_file, user_id)
            
            # Save to database
            report_id = self.save_report_to_db(user_id, validation["file_info"], file_path)
            
            if report_id:
                return {
                    "success": True,
                    "report_id": report_id,
                    "file_path": file_path,
                    "file_info": validation["file_info"]
                }
            else:
                return {"success": False, "errors": ["Database save failed"]}
                
        except Exception as e:
            return {"success": False, "errors": [f"Upload failed: {str(e)}"]}
    
    def process_bulk_upload(self, uploaded_files: List, user_id: str) -> Dict[str, Any]:
        """Process multiple file uploads"""
        results = {
            "successful_uploads": [],
            "failed_uploads": [],
            "total_files": len(uploaded_files)
        }
        
        progress_bar = st.progress(0)
        status_text = st.empty()
        
        for i, uploaded_file in enumerate(uploaded_files):
            status_text.text(f"Processing {uploaded_file.name}...")
            
            result = self.process_single_upload(uploaded_file, user_id)
            
            if result["success"]:
                results["successful_uploads"].append({
                    "filename": uploaded_file.name,
                    "report_id": result["report_id"]
                })
            else:
                results["failed_uploads"].append({
                    "filename": uploaded_file.name,
                    "errors": result["errors"]
                })
            
            # Update progress
            progress_bar.progress((i + 1) / len(uploaded_files))
        
        progress_bar.empty()
        status_text.empty()
        
        return results

def show_upload_interface():
    """Display file upload interface"""
    if 'user_id' not in st.session_state:
        st.error("Please log in to upload files")
        return
    
    upload_manager = FileUploadManager()
    
    st.header("📤 Upload Your Medical Reports")
    
    # Upload mode selection
    upload_mode = st.radio(
        "Choose upload mode:",
        ["📄 Single Report", "📁 Multiple Reports", "🗜️ Zip Archive"],
        horizontal=True
    )
    
    if upload_mode == "📄 Single Report":
        st.subheader("Upload Single Report")
        
        uploaded_file = st.file_uploader(
            "Choose your medical report",
            type=settings.ALLOWED_EXTENSIONS,
            help=f"Supported formats: {', '.join(settings.ALLOWED_EXTENSIONS)}"
        )
        
        if uploaded_file:
            # Show file preview
            col1, col2, col3 = st.columns(3)
            with col1:
                st.metric("File Name", uploaded_file.name)
            with col2:
                st.metric("File Size", f"{uploaded_file.size / 1024:.1f} KB")
            with col3:
                st.metric("File Type", uploaded_file.type)
            
            if st.button("🚀 Upload & Process"):
                with st.spinner("Uploading file..."):
                    result = upload_manager.process_single_upload(uploaded_file, st.session_state.user_id)
                
                if result["success"]:
                    st.success(f"✅ File uploaded successfully!")
                    st.info("File is now queued for AI analysis...")
                    
                    # Store in session for processing
                    if 'pending_reports' not in st.session_state:
                        st.session_state.pending_reports = []
                    st.session_state.pending_reports.append(result["report_id"])
                    
                else:
                    st.error("Upload failed:")
                    for error in result["errors"]:
                        st.error(f"• {error}")
    
    elif upload_mode == "📁 Multiple Reports":
        st.subheader("Upload Multiple Reports")
        
        uploaded_files = st.file_uploader(
            "Choose multiple reports",
            type=settings.ALLOWED_EXTENSIONS,
            accept_multiple_files=True,
            help=f"You can select up to 10 files. Supported formats: {', '.join(settings.ALLOWED_EXTENSIONS)}"
        )
        
        if uploaded_files:
            if len(uploaded_files) > 10:
                st.warning("⚠️ Maximum 10 files allowed at once. Please select fewer files.")
            else:
                st.write(f"📊 Selected {len(uploaded_files)} files:")
                
                # Show file summary
                total_size = sum(f.size for f in uploaded_files)
                for f in uploaded_files:
                    st.write(f"• {f.name} ({f.size / 1024:.1f} KB)")
                
                st.write(f"**Total size:** {total_size / (1024*1024):.1f} MB")
                
                if st.button("🚀 Upload All Files"):
                    with st.spinner("Processing bulk upload..."):
                        results = upload_manager.process_bulk_upload(uploaded_files, st.session_state.user_id)
                    
                    # Show results
                    col1, col2 = st.columns(2)
                    
                    with col1:
                        st.success(f"✅ Successfully uploaded: {len(results['successful_uploads'])}")
                        for upload in results['successful_uploads']:
                            st.write(f"• {upload['filename']}")
                    
                    with col2:
                        if results['failed_uploads']:
                            st.error(f"❌ Failed uploads: {len(results['failed_uploads'])}")
                            for failed in results['failed_uploads']:
                                st.write(f"• {failed['filename']}: {', '.join(failed['errors'])}")
                    
                    # Add successful uploads to pending processing
                    if 'pending_reports' not in st.session_state:
                        st.session_state.pending_reports = []
                    
                    for upload in results['successful_uploads']:
                        st.session_state.pending_reports.append(upload['report_id'])
    
    elif upload_mode == "🗜️ Zip Archive":
        st.subheader("Upload Zip Archive")
        st.info("📁 Upload a ZIP file containing multiple medical reports")
        
        zip_file = st.file_uploader(
            "Choose ZIP archive",
            type=['zip'],
            help="ZIP file containing PDF, image, or CSV files"
        )
        
        if zip_file:
            if st.button("🚀 Extract & Upload"):
                with st.spinner("Extracting and processing files..."):
                    # Extract and process zip file
                    extracted_files = extract_zip_file(zip_file)
                    if extracted_files:
                        results = upload_manager.process_bulk_upload(extracted_files, st.session_state.user_id)
                        
                        st.success(f"✅ Processed {results['total_files']} files from ZIP archive")
                        st.write(f"Successful: {len(results['successful_uploads'])}")
                        st.write(f"Failed: {len(results['failed_uploads'])}")
    
    # Show pending files awaiting processing
    if 'pending_reports' in st.session_state and st.session_state.pending_reports:
        st.subheader("⏳ Files Awaiting AI Analysis")
        st.write(f"You have {len(st.session_state.pending_reports)} files queued for processing.")
        
        if st.button("🧠 Start AI Analysis"):
            # Trigger AI processing
            st.session_state.start_ai_processing = True
            st.rerun()

def extract_zip_file(zip_file):
    """Extract files from ZIP archive"""
    try:
        with zipfile.ZipFile(zip_file, 'r') as zip_ref:
            extracted_files = []
            for file_info in zip_ref.filelist:
                if not file_info.is_dir():
                    # Check if file extension is allowed
                    file_ext = file_info.filename.split('.')[-1].lower()
                    if file_ext in settings.ALLOWED_EXTENSIONS:
                        file_data = zip_ref.read(file_info.filename)
                        # Create a file-like object
                        import io
                        file_obj = io.BytesIO(file_data)
                        file_obj.name = file_info.filename
                        extracted_files.append(file_obj)
            
            return extracted_files
    except Exception as e:
        st.error(f"Failed to extract ZIP file: {str(e)}")
        return []

# Global upload manager instance
upload_manager = FileUploadManager()
