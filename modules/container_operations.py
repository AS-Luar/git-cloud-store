#!/usr/bin/env python3
"""Container start/stop operations for VPS backup system."""

import subprocess
import logging
from typing import List

from .container_discovery import get_containers_using_volumes

logger = logging.getLogger(__name__)


def stop_containers_using_volumes(volume_names: List[str], config: dict = None) -> bool:
    """
    Stop only containers that are using the specified volumes.
    This prevents unnecessary service interruption for unrelated containers.
    
    Args:
        volume_names: List of volume names being backed up
        config: Optional configuration dictionary
        
    Returns:
        bool: True if all relevant containers stopped successfully, False otherwise
    """
    try:
        # Find containers using the specified volumes
        relevant_containers = get_containers_using_volumes(volume_names)
        
        if not relevant_containers:
            logger.info("No containers using target volumes - nothing to stop")
            return True
        
        logger.info(f"Stopping {len(relevant_containers)} containers using target volumes...")
        for container_id in relevant_containers:
            logger.info(f"  - Stopping container: {container_id}")
        
        # Get configurable timeout
        from .config_loader import get_performance_settings
        perf_settings = get_performance_settings(config)
        container_stop_timeout = perf_settings['container_stop_timeout']
        
        # Stop the relevant containers
        result = subprocess.run(
            ['docker', 'stop'] + relevant_containers,
            capture_output=True, text=True, timeout=container_stop_timeout
        )
        
        if result.returncode == 0:
            logger.info(f"✓ Successfully stopped {len(relevant_containers)} relevant containers")
            return True
        else:
            logger.error(f"Failed to stop containers: {result.stderr}")
            return False
            
    except subprocess.TimeoutExpired:
        logger.error(f"Container stop operation timed out after {container_stop_timeout} seconds")
        return False
    except Exception as e:
        logger.error(f"Error stopping containers using volumes: {e}")
        return False


def stop_all_containers(config: dict = None) -> bool:
    """
    Stop all running Docker containers.
    This is the legacy approach - use stop_containers_using_volumes() for selective stopping.
    
    Args:
        config: Optional configuration dictionary
    
    Returns:
        bool: True if all containers stopped successfully, False otherwise
    """
    try:
        from .container_discovery import get_running_containers
        
        # Get list of running containers first
        running_containers = get_running_containers()
        
        if not running_containers:
            logger.info("No running containers to stop")
            return True
        
        logger.info(f"Stopping {len(running_containers)} running containers...")
        for container_id in running_containers:
            logger.info(f"  - Stopping container: {container_id}")
        
        # Get configurable timeout
        from .config_loader import get_performance_settings
        perf_settings = get_performance_settings(config)
        container_stop_timeout = perf_settings['container_stop_timeout']
        
        # Stop all containers
        result = subprocess.run(
            ['docker', 'stop'] + running_containers,
            capture_output=True, text=True, timeout=container_stop_timeout
        )
        
        if result.returncode == 0:
            logger.info(f"✓ Successfully stopped {len(running_containers)} containers")
            return True
        else:
            logger.error(f"Failed to stop containers: {result.stderr}")
            return False
            
    except subprocess.TimeoutExpired:
        logger.error(f"Container stop operation timed out after {container_stop_timeout} seconds")
        return False
    except Exception as e:
        logger.error(f"Error stopping containers: {e}")
        return False


def start_container(container_id: str) -> bool:
    """
    Start a specific container by ID.
    
    Args:
        container_id: Container ID to start
        
    Returns:
        bool: True if started successfully, False otherwise
    """
    try:
        logger.info(f"Starting container: {container_id}")
        
        result = subprocess.run(
            ['docker', 'start', container_id],
            capture_output=True, text=True, timeout=30  # Individual container operations use default timeout
        )
        
        if result.returncode == 0:
            logger.info(f"✓ Successfully started container: {container_id}")
            return True
        else:
            logger.error(f"Failed to start container {container_id}: {result.stderr}")
            return False
            
    except subprocess.TimeoutExpired:
        logger.error(f"Container start timed out for {container_id}")
        return False
    except Exception as e:
        logger.error(f"Error starting container {container_id}: {e}")
        return False


def restart_container(container_id: str) -> bool:
    """
    Restart a specific container by ID.
    
    Args:
        container_id: Container ID to restart
        
    Returns:
        bool: True if restarted successfully, False otherwise
    """
    try:
        logger.info(f"Restarting container: {container_id}")
        
        result = subprocess.run(
            ['docker', 'restart', container_id],
            capture_output=True, text=True, timeout=60  # Restart operations use default timeout
        )
        
        if result.returncode == 0:
            logger.info(f"✓ Successfully restarted container: {container_id}")
            return True
        else:
            logger.error(f"Failed to restart container {container_id}: {result.stderr}")
            return False
            
    except subprocess.TimeoutExpired:
        logger.error(f"Container restart timed out for {container_id}")
        return False
    except Exception as e:
        logger.error(f"Error restarting container {container_id}: {e}")
        return False


def log_container_operation(operation: str, success: bool, details: str = "") -> None:
    """
    Log container management operations for debugging.
    
    Args:
        operation: Operation performed (e.g., "stop_selective", "restart_compose")
        success: Whether operation was successful
        details: Additional details about the operation
    """
    status = "SUCCESS" if success else "FAILED"
    log_msg = f"Container operation {operation}: {status}"
    
    if details:
        log_msg += f" - {details}"
    
    if success:
        logger.info(log_msg)
    else:
        logger.error(log_msg)


if __name__ == "__main__":
    # Quick test if run directly
    logging.basicConfig(level=logging.INFO)
    
    print("=== Container Operations Test ===")
    print("Testing selective container stopping...")
    
    # Test with N8N volume
    test_volumes = ["n8n_n8n_data"]
    result = stop_containers_using_volumes(test_volumes)
    print(f"Selective stop result: {result}")
    
    print("Container operations module loaded successfully")