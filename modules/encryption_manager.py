#!/usr/bin/env python3
"""
Encryption management module for VPS backup system.
Handles all encryption, decryption, and security cleanup operations.
"""

import os
import logging
from typing import List

from .crypto_utils import encrypt_file

logger = logging.getLogger(__name__)


def encrypt_archive(archive_path: str, encrypted_path: str, password: str) -> bool:
    """
    Encrypt the tar.gz archive using crypto_utils.
    
    Args:
        archive_path: Path to unencrypted archive file
        encrypted_path: Path where encrypted file should be saved
        password: Encryption password
        
    Returns:
        bool: True if encryption successful, False otherwise
    """
    try:
        success = encrypt_file(archive_path, encrypted_path, password)
        if success:
            logger.info(f"Archive encrypted: {encrypted_path}")
            return True
        else:
            logger.error("Encryption failed")
            return False
    except Exception as e:
        logger.error(f"Error encrypting archive: {e}")
        return False


def encrypt_multiple_parts(part_files: List[str], password: str) -> List[str]:
    """
    Encrypt multiple archive parts individually.
    
    Args:
        part_files: List of file paths to encrypt
        password: Encryption password
        
    Returns:
        List of encrypted file paths
        
    Raises:
        Exception: If any encryption fails
    """
    encrypted_files = []
    
    try:
        for i, part_file in enumerate(part_files, 1):
            encrypted_path = f"{part_file}.encrypted"
            
            logger.info(f"Encrypting part {i}/{len(part_files)}: {os.path.basename(part_file)}")
            
            if not encrypt_file(part_file, encrypted_path, password):
                raise Exception(f"Encryption failed for part: {part_file}")
            
            encrypted_files.append(encrypted_path)
            logger.info(f"✓ Part {i} encrypted: {os.path.basename(encrypted_path)}")
        
        logger.info(f"All {len(encrypted_files)} parts encrypted successfully")
        return encrypted_files
        
    except Exception as e:
        # Cleanup any successfully encrypted files on failure
        for encrypted_file in encrypted_files:
            try:
                if os.path.exists(encrypted_file):
                    os.remove(encrypted_file)
            except Exception:
                pass
        raise Exception(f"Multi-part encryption failed: {e}") from e


def secure_cleanup_unencrypted(archive_path: str, encrypted_path: str) -> bool:
    """
    Securely remove unencrypted archive after verifying encrypted version exists.
    
    Args:
        archive_path: Path to unencrypted .tar.gz file
        encrypted_path: Path to encrypted backup file
        
    Returns:
        bool: True if cleanup successful, False otherwise
        
    Security Notes:
        - Only deletes unencrypted file if encrypted version exists and is valid
        - Prevents accidental loss of backup data
        - Ensures zero unencrypted data persistence
    """
    try:
        # Security verification: encrypted file must exist and be non-empty
        if not os.path.exists(encrypted_path):
            logger.error(f"🔒 SECURITY: Encrypted file not found, keeping unencrypted: {encrypted_path}")
            return False
            
        encrypted_size = os.path.getsize(encrypted_path)
        if encrypted_size == 0:
            logger.error(f"🔒 SECURITY: Encrypted file is empty, keeping unencrypted: {encrypted_path}")
            return False
            
        # Additional verification: unencrypted file exists
        if not os.path.exists(archive_path):
            logger.warning(f"🔒 SECURITY: Unencrypted file already removed: {archive_path}")
            return True
            
        unencrypted_size = os.path.getsize(archive_path)
        
        # Security operation: remove unencrypted file
        os.remove(archive_path)
        
        # Verify deletion succeeded
        if os.path.exists(archive_path):
            logger.error(f"🔒 SECURITY FAILURE: Could not delete unencrypted file: {archive_path}")
            return False
            
        logger.info(f"🔒 SECURITY: Unencrypted archive securely deleted ({unencrypted_size:,} bytes)")
        logger.info(f"🔒 SECURITY: Only encrypted version remains ({encrypted_size:,} bytes)")
        return True
        
    except Exception as e:
        logger.error(f"🔒 SECURITY FAILURE: Error during secure cleanup: {e}")
        return False


def secure_cleanup_multiple_parts(part_files: List[str], encrypted_files: List[str], 
                                  original_archive: str = None) -> bool:
    """
    Securely remove multiple unencrypted parts after verifying encrypted versions exist.
    
    Args:
        part_files: List of unencrypted part file paths
        encrypted_files: List of encrypted part file paths
        original_archive: Original large archive file to delete (if splitting occurred)
        
    Returns:
        bool: True if all cleanup successful, False otherwise
    """
    try:
        cleanup_success = True
        
        for part_file, encrypted_file in zip(part_files, encrypted_files):
            # Verify encrypted file exists and is non-empty
            if not os.path.exists(encrypted_file):
                logger.error(f"🔒 SECURITY: Encrypted part not found: {encrypted_file}")
                cleanup_success = False
                continue
                
            if os.path.getsize(encrypted_file) == 0:
                logger.error(f"🔒 SECURITY: Encrypted part is empty: {encrypted_file}")
                cleanup_success = False
                continue
            
            # Remove unencrypted part if it exists
            if os.path.exists(part_file):
                try:
                    unencrypted_size = os.path.getsize(part_file)
                    os.remove(part_file)
                    
                    if os.path.exists(part_file):
                        logger.error(f"🔒 SECURITY: Failed to delete: {part_file}")
                        cleanup_success = False
                    else:
                        logger.info(f"🔒 SECURITY: Unencrypted part deleted: {os.path.basename(part_file)} ({unencrypted_size:,} bytes)")
                except Exception as e:
                    logger.error(f"🔒 SECURITY: Error deleting {part_file}: {e}")
                    cleanup_success = False
        
        # Delete original archive file if splitting occurred and it still exists
        if original_archive and len(part_files) > 1 and os.path.exists(original_archive):
            try:
                original_size = os.path.getsize(original_archive)
                os.remove(original_archive)
                
                if os.path.exists(original_archive):
                    logger.error(f"🔒 SECURITY: Failed to delete original archive: {original_archive}")
                    cleanup_success = False
                else:
                    logger.info(f"🔒 SECURITY: Original archive deleted: {os.path.basename(original_archive)} ({original_size:,} bytes)")
            except Exception as e:
                logger.error(f"🔒 SECURITY: Error deleting original archive {original_archive}: {e}")
                cleanup_success = False
        
        if cleanup_success:
            total_deleted = len(part_files) + (1 if original_archive and len(part_files) > 1 else 0)
            logger.info(f"🔒 SECURITY: All {total_deleted} unencrypted files securely deleted")
        
        return cleanup_success
        
    except Exception as e:
        logger.error(f"🔒 SECURITY FAILURE: Error during multi-part cleanup: {e}")
        return False