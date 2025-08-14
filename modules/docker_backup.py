#!/usr/bin/env python3
"""Docker volume backup and restore utilities for VPS backup system."""

import subprocess
import os
import json


def backup_volume(volume_name, backup_dir):
    """
    Copy Docker volume contents to local directory.
    
    Args:
        volume_name (str): Name of Docker volume to backup
        backup_dir (str): Local directory to store backup
        
    Returns:
        bool: True if backup successful, False otherwise
    """
    try:
        # Ensure backup directory exists
        os.makedirs(backup_dir, exist_ok=True)
        
        # Docker command to copy volume contents
        cmd = [
            'docker', 'run', '--rm',
            '-v', f'{volume_name}:/source',
            '-v', f'{backup_dir}:/backup',
            'alpine', 'cp', '-a', '/source/.', '/backup/'
        ]
        
        result = subprocess.run(cmd, capture_output=True, text=True)
        return result.returncode == 0
        
    except Exception:
        return False


def restore_volume(backup_dir, volume_name):
    """
    Restore directory contents to Docker volume.
    
    Args:
        backup_dir (str): Local directory containing backup
        volume_name (str): Name of Docker volume to restore to
        
    Returns:
        bool: True if restore successful, False otherwise
    """
    try:
        # Create volume if it doesn't exist
        subprocess.run(['docker', 'volume', 'create', volume_name], 
                      capture_output=True)
        
        # Docker command to restore contents
        cmd = [
            'docker', 'run', '--rm',
            '-v', f'{backup_dir}:/source',
            '-v', f'{volume_name}:/destination',
            'alpine', 'cp', '-a', '/source/.', '/destination/'
        ]
        
        result = subprocess.run(cmd, capture_output=True, text=True)
        return result.returncode == 0
        
    except Exception:
        return False


def list_volumes():
    """
    Get list of all Docker volumes.
    
    Returns:
        list: Volume names, empty list if error
    """
    try:
        result = subprocess.run(
            ['docker', 'volume', 'ls', '--format', '{{.Name}}'],
            capture_output=True, text=True
        )
        
        if result.returncode == 0:
            return [name.strip() for name in result.stdout.split('\n') if name.strip()]
        return []
        
    except Exception:
        return []


def get_volume_size(volume_name):
    """
    Get Docker volume size in MB.
    
    Args:
        volume_name (str): Name of Docker volume
        
    Returns:
        float: Size in MB, 0.0 if error
    """
    try:
        cmd = [
            'docker', 'run', '--rm',
            '-v', f'{volume_name}:/data',
            'alpine', 'du', '-sm', '/data'
        ]
        
        result = subprocess.run(cmd, capture_output=True, text=True)
        
        if result.returncode == 0:
            # Parse output like "54	/data"
            size_str = result.stdout.split()[0]
            return float(size_str)
        return 0.0
        
    except Exception:
        return 0.0


if __name__ == "__main__":
    # Quick test if run directly
    volumes = list_volumes()
    print(f"Found {len(volumes)} Docker volumes")
    for vol in volumes:
        size = get_volume_size(vol)
        print(f"  {vol}: {size}MB")
