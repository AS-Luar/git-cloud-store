#!/usr/bin/env python3
"""
Archive management module for VPS backup system.
Handles data collection and archive creation operations.
"""

import os
import shutil
import tarfile
import logging
from typing import Dict, Any
from pathlib import Path

from .config_loader import get_docker_volumes, get_home_paths, expand_home_paths
from .docker_backup import backup_volume
from .system_collector import collect_system_configurations

logger = logging.getLogger(__name__)


def collect_all_data(temp_dir: str, config: Dict[str, Any]) -> bool:
    """
    Gather all backup data into temporary directory structure.
    
    Args:
        temp_dir: Temporary directory for collecting backup data
        config: Validated configuration dictionary
        
    Returns:
        bool: True if collection successful, False otherwise
    """
    try:
        # Create directory structure
        docker_dir = os.path.join(temp_dir, 'docker')
        home_dir = os.path.join(temp_dir, 'home') 
        system_dir = os.path.join(temp_dir, 'system')
        
        for dir_path in [docker_dir, home_dir, system_dir]:
            os.makedirs(dir_path, exist_ok=True)
        
        # Backup Docker volumes from configuration
        logger.info("Collecting Docker volumes...")
        configured_volumes = get_docker_volumes(config)
        
        for volume in configured_volumes:
            volume_backup_dir = os.path.join(docker_dir, volume)
            if backup_volume(volume, volume_backup_dir):
                logger.info(f"Docker volume backed up: {volume}")
            else:
                logger.error(f"Failed to backup Docker volume: {volume}")
        
        # Backup home directories from configuration
        logger.info("Collecting home directories...")
        home_paths = get_home_paths(config)
        expanded_paths = expand_home_paths(home_paths)
        
        for original_path, expanded_path in zip(home_paths, expanded_paths):
            if os.path.exists(expanded_path):
                dest = os.path.join(home_dir, os.path.basename(expanded_path))
                try:
                    if os.path.isdir(expanded_path):
                        shutil.copytree(expanded_path, dest, dirs_exist_ok=True)
                    else:
                        shutil.copy2(expanded_path, dest)
                    logger.info(f"Home path backed up: {original_path}")
                except Exception as e:
                    logger.error(f"Failed to backup home path {original_path}: {str(e)}")
                    continue
            else:
                logger.warning(f"Home path not found: {original_path}")
        
        # Export system configurations using dedicated collector
        system_result = collect_system_configurations(system_dir)
        if system_result['success']:
            logger.info("System configurations collected successfully")
        else:
            logger.warning("Some system configurations could not be collected")
        
        return True
        
    except Exception as e:
        logger.error(f"Error collecting data: {e}")
        return False


def create_archive(temp_dir: str, output_path: str) -> bool:
    """
    Create compressed tar.gz of all collected data.
    
    Args:
        temp_dir: Directory containing collected backup data
        output_path: Path where archive should be created
        
    Returns:
        bool: True if archive creation successful, False otherwise
    """
    try:
        with tarfile.open(output_path, 'w:gz') as tar:
            tar.add(temp_dir, arcname='backup')
        logger.info(f"Archive created: {output_path}")
        return True
    except Exception as e:
        logger.error(f"Error creating archive: {e}")
        return False