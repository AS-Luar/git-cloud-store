#!/usr/bin/env python3
"""
VPS Backup Orchestrator - Entry point for backup system
Delegates to modular workflow components following CODE_STANDARDS.md
"""

import os
import tempfile
import logging
from datetime import datetime

from modules.config_loader import (
    load_config, get_docker_volumes, get_settings, get_github_config, 
    get_backup_base_directory
)
from modules.volume_discovery import discover_all_volumes, compare_with_config, print_discovery_report, update_config_with_discovered_volumes
from modules.backup_workflow import (
    setup_backup_directories, execute_backup_workflow, 
    manage_container_lifecycle, finalize_backup, restart_containers_after_backup
)

# Configure logger
logger = logging.getLogger(__name__)




def setup_logging() -> None:
    """Configure logging for the backup system."""
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S'
    )



def main() -> bool:
    """Orchestrate the complete backup process."""
    setup_logging()
    logger.info("=== VPS Backup System Starting ===")
    
    try:
        # Step 1: Load configuration
        logger.info("Loading configuration...")
        config = load_config()
        settings = get_settings(config)
        github_config = get_github_config(config)
        
        # Step 2: Volume discovery phase
        logger.info("Running volume discovery...")
        try:
            discovered = discover_all_volumes()
            configured = get_docker_volumes(config)
            new_vols, missing_vols = compare_with_config(discovered, configured)
            
            if new_vols:
                logger.info(f"Found {len(new_vols)} new volumes - adding as comments to config.yml")
                config_path = os.path.join(os.path.dirname(__file__), "config.yml")
                updated = update_config_with_discovered_volumes(config_path, new_vols)
                if updated:
                    logger.info("✓ Config updated with discovered volumes as comments")
                
            if new_vols or missing_vols:
                print_discovery_report(discovered, configured)
                logger.info(f"Discovery: {len(new_vols)} new, {len(missing_vols)} missing volumes")
            else:
                logger.info("Volume discovery: all configured volumes found, no new volumes detected")
        except Exception as e:
            logger.warning(f"Volume discovery failed: {e}. Proceeding with configured volumes only.")
        
        # Step 3: Get encryption password
        encryption_key_env = settings['encryption_key_env']
        password = os.environ.get(encryption_key_env)
        if not password:
            logger.error(f"Error: {encryption_key_env} environment variable not set")
            return False
        
        # Step 4: Setup backup directories with rotation (current/last)
        backup_base_dir = get_backup_base_directory(config)
        current_dir = setup_backup_directories(backup_base_dir, config)
        
        timestamp = datetime.now().strftime('%Y-%m-%d-%H-%M')
        archive_path = os.path.join(current_dir, f"backup-{timestamp}.tar.gz")
        encrypted_path = f"{archive_path}.encrypted"
        
        # Step 5: Stop containers to prevent database corruption
        configured_volumes = get_docker_volumes(config)
        
        stop_success, _ = manage_container_lifecycle(configured_volumes)
        if not stop_success:
            logger.error("Failed to stop relevant containers - backup may cause database corruption")
            return False
        
        try:
            # Step 6: Execute backup workflow
            with tempfile.TemporaryDirectory() as temp_dir:
                logger.info(f"Using temporary directory: {temp_dir}")
                
                # Execute main backup workflow
                workflow_success, encrypted_files = execute_backup_workflow(
                    temp_dir, config, archive_path, password
                )
                
                if not workflow_success:
                    logger.error("Backup workflow failed")
                    return False
                
                # Finalize backup (git management and GitHub push)
                if not finalize_backup(encrypted_files, github_config, backup_base_dir, configured_volumes, config):
                    logger.error("Backup finalization failed")
                    return False
                    
            return True
            
        except Exception as e:
            logger.error(f"Backup process failed: {e}")
            return False
            
        finally:
            # Step 7: Always restart containers after backup operations
            restart_containers_after_backup(configured_volumes)

    except Exception as e:
        logger.error(f"Critical backup system error: {e}")
        return False


if __name__ == "__main__":
    main()