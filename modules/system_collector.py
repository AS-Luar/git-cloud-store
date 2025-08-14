#!/usr/bin/env python3
"""
System configuration collector for VPS backup system.
Handles UFW, cron, package collection and system introspection.
"""

import subprocess
import json
import logging
from typing import Dict, Any, Optional
from pathlib import Path


# Configure logger
logger = logging.getLogger(__name__)


class SystemCollectionError(Exception):
    """Raised when system configuration collection fails."""
    pass


def collect_system_configurations(system_dir: str) -> Dict[str, Any]:
    """
    Collect system configurations including UFW, cron, and packages.
    
    Args:
        system_dir: Directory path to store system configuration data
        
    Returns:
        Dict containing collected system data and collection status
        
    Raises:
        SystemCollectionError: If system directory creation or data export fails
    """
    try:
        # Ensure system directory exists
        system_path = Path(system_dir)
        system_path.mkdir(parents=True, exist_ok=True)
        
        logger.info("Collecting system configurations...")
        
        # Collect all system data
        system_data = {}
        collection_status = {
            'ufw_status': False,
            'crontab': False,
            'dpkg_packages': False,
            'snap_packages': False
        }
        
        # UFW rules
        ufw_data, collection_status['ufw_status'] = _collect_ufw_status()
        system_data['ufw_status'] = ufw_data
        
        # Cron jobs
        crontab_data, collection_status['crontab'] = _collect_crontab()
        system_data['crontab'] = crontab_data
        
        # Package lists
        dpkg_data, collection_status['dpkg_packages'] = _collect_dpkg_packages()
        system_data['dpkg_packages'] = dpkg_data
        
        snap_data, collection_status['snap_packages'] = _collect_snap_packages()
        system_data['snap_packages'] = snap_data
        
        # Save system data as JSON
        config_file = system_path / 'system_config.json'
        with open(config_file, 'w', encoding='utf-8') as f:
            json.dump(system_data, f, indent=2)
        
        # Log collection summary
        successful = sum(collection_status.values())
        total = len(collection_status)
        logger.info(f"System configurations collected: {successful}/{total} successful")
        
        if successful == 0:
            logger.warning("No system configurations could be collected")
        
        return {
            'system_data': system_data,
            'collection_status': collection_status,
            'config_file': str(config_file),
            'success': True
        }
        
    except Exception as e:
        logger.error(f"Failed to collect system configurations: {e}")
        raise SystemCollectionError(f"System configuration collection failed: {e}") from e


def _collect_ufw_status() -> tuple[str, bool]:
    """
    Collect UFW firewall status.
    
    Returns:
        Tuple of (ufw_status_output, success_flag)
    """
    try:
        result = subprocess.run(['ufw', 'status'], capture_output=True, text=True, timeout=10)
        if result.returncode == 0:
            logger.debug("UFW status collected successfully")
            return result.stdout, True
        else:
            logger.warning(f"UFW command failed with return code {result.returncode}")
            return f"UFW command failed: {result.stderr}", False
            
    except subprocess.TimeoutExpired:
        logger.warning("UFW status collection timed out")
        return "UFW status collection timed out", False
    except FileNotFoundError:
        logger.warning("UFW command not found")
        return "UFW not installed or not in PATH", False
    except Exception as e:
        logger.warning(f"Error collecting UFW status: {e}")
        return f"Error reading UFW status: {str(e)}", False


def _collect_crontab() -> tuple[str, bool]:
    """
    Collect user crontab entries.
    
    Returns:
        Tuple of (crontab_output, success_flag)
    """
    try:
        result = subprocess.run(['crontab', '-l'], capture_output=True, text=True, timeout=10)
        if result.returncode == 0:
            logger.debug("Crontab collected successfully")
            return result.stdout, True
        else:
            # Return code 1 usually means "no crontab" which is valid
            logger.debug("No crontab found for current user")
            return "No crontab entries found", True
            
    except subprocess.TimeoutExpired:
        logger.warning("Crontab collection timed out")
        return "Crontab collection timed out", False
    except FileNotFoundError:
        logger.warning("Crontab command not found")
        return "Crontab command not available", False
    except Exception as e:
        logger.warning(f"Error collecting crontab: {e}")
        return f"Error reading crontab: {str(e)}", False


def _collect_dpkg_packages() -> tuple[str, bool]:
    """
    Collect installed dpkg packages.
    
    Returns:
        Tuple of (package_list_output, success_flag)
    """
    try:
        result = subprocess.run(['dpkg', '--get-selections'], capture_output=True, text=True, timeout=30)
        if result.returncode == 0:
            package_count = len(result.stdout.splitlines())
            logger.debug(f"Collected {package_count} dpkg packages")
            return result.stdout, True
        else:
            logger.warning(f"dpkg command failed with return code {result.returncode}")
            return f"dpkg command failed: {result.stderr}", False
            
    except subprocess.TimeoutExpired:
        logger.warning("dpkg package collection timed out")
        return "dpkg package collection timed out", False
    except FileNotFoundError:
        logger.warning("dpkg command not found")
        return "dpkg not available (not a Debian-based system)", False
    except Exception as e:
        logger.warning(f"Error collecting dpkg packages: {e}")
        return f"Error reading dpkg packages: {str(e)}", False


def _collect_snap_packages() -> tuple[str, bool]:
    """
    Collect installed snap packages.
    
    Returns:
        Tuple of (snap_list_output, success_flag)
    """
    try:
        result = subprocess.run(['snap', 'list'], capture_output=True, text=True, timeout=30)
        if result.returncode == 0:
            # Count packages (subtract header line)
            package_count = max(0, len(result.stdout.splitlines()) - 1)
            logger.debug(f"Collected {package_count} snap packages")
            return result.stdout, True
        else:
            logger.warning(f"snap command failed with return code {result.returncode}")
            return f"snap command failed: {result.stderr}", False
            
    except subprocess.TimeoutExpired:
        logger.warning("snap package collection timed out")
        return "snap package collection timed out", False
    except FileNotFoundError:
        logger.debug("snap command not found (snap not installed)")
        return "snap not installed", True  # This is acceptable
    except Exception as e:
        logger.warning(f"Error collecting snap packages: {e}")
        return f"Error reading snap packages: {str(e)}", False


if __name__ == "__main__":
    # Quick test when run directly
    import tempfile
    
    try:
        with tempfile.TemporaryDirectory() as temp_dir:
            result = collect_system_configurations(temp_dir)
            
            print("✓ System configuration collection test completed")
            print(f"  Config file: {result['config_file']}")
            print(f"  Success status: {result['success']}")
            
            status = result['collection_status']
            successful = sum(status.values())
            total = len(status)
            print(f"  Collection status: {successful}/{total} successful")
            
            for component, success in status.items():
                symbol = "✓" if success else "✗"
                print(f"    {symbol} {component}")
                
    except SystemCollectionError as e:
        print(f"✗ System collection test failed: {e}")
    except Exception as e:
        print(f"✗ Unexpected error: {e}")