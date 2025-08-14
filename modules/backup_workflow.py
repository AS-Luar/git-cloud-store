#!/usr/bin/env python3
"""
Backup workflow module for VPS backup system.
Handles workflow orchestration, directory management, and backup execution.
"""

import os
import shutil
import tempfile
import logging
from datetime import datetime
from typing import Dict, Any, List, Tuple

from .archive_manager import collect_all_data, create_archive
from .encryption_manager import encrypt_multiple_parts, secure_cleanup_multiple_parts
from .file_splitter import check_and_split_large_archive
from .github_manager import push_multiple_parts_to_github
from .container_manager import safe_container_management, safe_container_restart
from .config_loader import get_docker_volumes, get_backup_subdirectory_names

logger = logging.getLogger(__name__)


def setup_backup_directories(backup_base_dir: str, config: Dict[str, Any] = None) -> str:
    """
    Setup backup directory rotation system with configurable subdirectory names.
    
    Args:
        backup_base_dir: Base backup directory path (e.g., ~/.backups)
        config: Optional configuration dictionary for subdirectory names
        
    Returns:
        str: Path to current directory where new backup should be created
        
    Directory Rotation Logic:
        1. Move current → last (if current exists)
        2. Create fresh current directory
        3. Return current directory path for backup operations
    """
    try:
        # Get configurable subdirectory names
        subdirs = get_backup_subdirectory_names(config)
        current_name = subdirs['current']
        last_name = subdirs['last']
        
        current_dir = os.path.join(backup_base_dir, current_name)
        last_dir = os.path.join(backup_base_dir, last_name)
        
        # Ensure base directory exists
        os.makedirs(backup_base_dir, exist_ok=True)
        
        # Step 1: Rotate directories (current → last)
        if os.path.exists(current_dir):
            # Remove old 'last' directory if it exists
            if os.path.exists(last_dir):
                logger.info(f"🗑️  Removing old '{last_name}' backup directory")
                shutil.rmtree(last_dir)
            
            # Move current → last (atomic operation)
            logger.info(f"📦 Moving {current_name} backup to '{last_name}' directory")
            shutil.move(current_dir, last_dir)
        
        # Step 2: Create fresh current directory
        os.makedirs(current_dir, exist_ok=True)
        logger.info(f"📁 Created fresh '{current_name}' backup directory: {current_dir}")
        
        return current_dir
        
    except Exception as e:
        logger.error(f"Error setting up backup directories: {e}")
        raise Exception(f"Failed to setup backup directories: {e}") from e


def execute_backup_workflow(temp_dir: str, config: Dict[str, Any], archive_path: str, 
                           password: str) -> Tuple[bool, List[str]]:
    """
    Execute the core backup workflow: collect data, create archive, split if needed, encrypt.
    
    Args:
        temp_dir: Temporary directory for data collection
        config: Backup configuration
        archive_path: Path where archive should be created
        password: Encryption password
        
    Returns:
        Tuple[bool, List[str]]: (success, list_of_encrypted_files)
    """
    try:
        logger.info("🔄 Executing backup workflow...")
        
        # Step 1: Data collection
        logger.info("📂 Collecting backup data...")
        if not collect_all_data(temp_dir, config):
            logger.error("Data collection failed")
            return False, []
        
        # Step 2: Archive creation
        logger.info("📦 Creating archive...")
        if not create_archive(temp_dir, archive_path):
            logger.error("Archive creation failed")
            return False, []
        
        # Step 3: Check size and split if necessary
        logger.info("🔍 Checking archive size and splitting if needed...")
        try:
            part_files = check_and_split_large_archive(archive_path, config)
            logger.info(f"Processing {len(part_files)} part(s)")
        except Exception as e:
            logger.error(f"File splitting failed: {e}")
            return False, []
        
        # Step 4: Encrypt all parts
        logger.info("🔒 Encrypting archive parts...")
        try:
            encrypted_files = encrypt_multiple_parts(part_files, password)
        except Exception as e:
            logger.error(f"Multi-part encryption failed: {e}")
            return False, []
        
        # Step 5: Secure cleanup of unencrypted parts
        logger.info("🧹 Performing secure cleanup...")
        if not secure_cleanup_multiple_parts(part_files, encrypted_files, archive_path):
            logger.error("Secure cleanup failed")
            return False, []
        
        logger.info("✅ Backup workflow completed successfully")
        return True, encrypted_files
        
    except Exception as e:
        logger.error(f"Backup workflow failed: {e}")
        return False, []


def manage_container_lifecycle(configured_volumes: List[str]) -> Tuple[bool, Dict[str, Any]]:
    """
    Manage container stopping and restarting for backup operations.
    
    Args:
        configured_volumes: List of volumes that need container management
        
    Returns:
        Tuple[bool, dict]: (stop_success, restart_result)
    """
    try:
        # Stop containers using specified volumes
        logger.info(f"🐳 Stopping containers using volumes: {configured_volumes}")
        stop_success, _ = safe_container_management(configured_volumes)
        
        if not stop_success:
            logger.error("Failed to stop relevant containers")
            return False, {"success": False, "error": "Container stop failed"}
        
        return True, {"success": True, "message": "Containers stopped successfully"}
        
    except Exception as e:
        logger.error(f"Error managing container lifecycle: {e}")
        return False, {"success": False, "error": str(e)}


def finalize_backup(encrypted_files: List[str], github_config: Dict[str, str], 
                   backup_base_dir: str, configured_volumes: List[str], config: Dict[str, Any] = None) -> bool:
    """
    Finalize backup by pushing to GitHub with integrated history management.
    
    Args:
        encrypted_files: List of encrypted backup files
        github_config: GitHub configuration
        backup_base_dir: Base backup directory for git operations
        configured_volumes: Volumes for container restart
        config: Optional configuration dictionary
        
    Returns:
        bool: True if finalization successful
    """
    try:
        # Push encrypted files to GitHub with automatic history management
        logger.info("⬆️ Pushing encrypted files to GitHub with history management...")
        if not push_multiple_parts_to_github(encrypted_files, github_config, config):
            logger.error("GitHub push failed")
            return False
        
        # Log success
        if len(encrypted_files) == 1:
            logger.info(f"🔒 SECURE: Backup completed successfully: {os.path.basename(encrypted_files[0])}")
        else:
            logger.info(f"🔒 SECURE: Multi-part backup completed successfully ({len(encrypted_files)} parts)")
        
        logger.info("🔒 SECURITY: No unencrypted data transmitted or persisted")
        return True
        
    except Exception as e:
        logger.error(f"Error finalizing backup: {e}")
        return False


def restart_containers_after_backup(configured_volumes: List[str]) -> bool:
    """
    Restart containers after backup operations complete.
    
    Args:
        configured_volumes: Volumes that were backed up
        
    Returns:
        bool: True if restart successful
    """
    try:
        logger.info("🐳 Restarting relevant containers after backup operations...")
        restart_result = safe_container_restart(configured_volumes)
        
        if restart_result["success"]:
            logger.info("✅ All relevant containers restarted successfully")
            return True
        else:
            logger.error(f"❌ Container restart failed: {restart_result.get('error', 'Unknown error')}")
            return False
        
    except Exception as e:
        logger.error(f"Error restarting containers: {e}")
        return False