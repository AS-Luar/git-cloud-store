#!/usr/bin/env python3
"""
VPS Backup System - Decrypt encrypted backup parts and combine them.
"""

import os
import sys
import argparse
import logging
import glob
from pathlib import Path
from typing import List, Optional

from modules.crypto_utils import decrypt_file, get_encryption_key_from_env
from modules.config_loader import load_config

# Configure logger
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


def find_encrypted_parts(backup_dir: str, pattern: str = "*.encrypted") -> List[str]:
    """Find all encrypted backup parts in directory."""
    backup_path = Path(backup_dir)
    if not backup_path.exists():
        raise FileNotFoundError(f"Backup directory not found: {backup_dir}")
    
    encrypted_files = list(backup_path.glob(pattern))
    encrypted_files.sort()  # Ensure proper order (aa, ab, ac)
    
    return [str(f) for f in encrypted_files]


def decrypt_backup_parts(backup_dir: str, password: str, output_name: Optional[str] = None) -> bool:
    """
    Decrypt all backup parts and combine them into a single archive.
    
    Args:
        backup_dir: Directory containing encrypted backup parts
        password: Encryption password
        output_name: Optional name for combined output file
        
    Returns:
        bool: True if successful, False otherwise
    """
    try:
        encrypted_parts = find_encrypted_parts(backup_dir)
        
        if not encrypted_parts:
            logger.error(f"No encrypted backup parts found in {backup_dir}")
            return False
        
        logger.info(f"Found {len(encrypted_parts)} encrypted parts:")
        for part in encrypted_parts:
            logger.info(f"  - {os.path.basename(part)}")
        
        # Decrypt each part
        decrypted_parts = []
        for part_path in encrypted_parts:
            part_name = os.path.basename(part_path)
            output_path = os.path.join(backup_dir, part_name.replace('.encrypted', '.decrypted'))
            
            logger.info(f"Decrypting {part_name}...")
            if decrypt_file(part_path, output_path, password):
                logger.info(f"✓ Successfully decrypted {part_name}")
                decrypted_parts.append(output_path)
            else:
                logger.error(f"✗ Failed to decrypt {part_name}")
                return False
        
        # Combine decrypted parts
        if decrypted_parts:
            if output_name:
                combined_path = os.path.join(backup_dir, output_name)
            else:
                # Auto-generate name from first part
                base_name = os.path.basename(decrypted_parts[0])
                base_name = base_name.replace('_part_aa.decrypted', '_combined.tar.gz')
                base_name = base_name.replace('.decrypted', '_combined.tar.gz')
                combined_path = os.path.join(backup_dir, base_name)
            
            logger.info(f"Combining {len(decrypted_parts)} parts into {os.path.basename(combined_path)}...")
            
            with open(combined_path, 'wb') as combined:
                for part_path in decrypted_parts:
                    with open(part_path, 'rb') as part_file:
                        combined.write(part_file.read())
            
            logger.info(f"✓ Combined backup saved to {combined_path}")
            return True
        
        return False
        
    except Exception as e:
        logger.error(f"Error during decryption: {e}")
        return False


def main():
    """Main entry point."""
    parser = argparse.ArgumentParser(
        description="Decrypt VPS backup parts and combine into single archive"
    )
    parser.add_argument(
        "backup_dir",
        help="Directory containing encrypted backup parts"
    )
    parser.add_argument(
        "-o", "--output",
        help="Output filename for combined backup (optional)"
    )
    parser.add_argument(
        "-p", "--pattern",
        default="*.encrypted",
        help="Pattern to match encrypted files (default: *.encrypted)"
    )
    parser.add_argument(
        "--keep-parts",
        action="store_true",
        help="Keep decrypted parts after combining"
    )
    
    args = parser.parse_args()
    
    # Load configuration (including .env file) to get encryption key
    try:
        logger.info("Loading configuration and environment variables...")
        config = load_config()
        logger.info("✓ Configuration loaded successfully")
    except Exception as e:
        logger.error(f"Failed to load configuration: {e}")
        logger.info("Make sure config.yml and .env files exist in the project directory")
        sys.exit(1)
    
    # Get encryption key from environment (now loaded from .env)
    password = get_encryption_key_from_env()
    if not password:
        logger.error("BACKUP_ENCRYPTION_KEY not found in environment")
        logger.info("Make sure .env file exists and contains BACKUP_ENCRYPTION_KEY")
        sys.exit(1)
    
    # Validate backup directory
    if not os.path.isdir(args.backup_dir):
        logger.error(f"Backup directory not found: {args.backup_dir}")
        sys.exit(1)
    
    logger.info(f"Starting decryption of backups in: {args.backup_dir}")
    
    # Decrypt and combine
    success = decrypt_backup_parts(args.backup_dir, password, args.output)
    
    if success:
        logger.info("✓ Backup decryption completed successfully!")
        
        # Clean up decrypted parts unless --keep-parts specified
        if not args.keep_parts:
            logger.info("Cleaning up temporary decrypted parts...")
            for part_file in glob.glob(os.path.join(args.backup_dir, "*.decrypted")):
                try:
                    os.remove(part_file)
                    logger.info(f"Removed {os.path.basename(part_file)}")
                except Exception as e:
                    logger.warning(f"Could not remove {part_file}: {e}")
    else:
        logger.error("✗ Backup decryption failed!")
        sys.exit(1)


if __name__ == "__main__":
    main()