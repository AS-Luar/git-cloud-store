#!/usr/bin/env python3
"""
Container management orchestrator for VPS backup system.
This module provides a unified interface to container management operations.
"""

import logging
from typing import List, Dict, Tuple

from .container_discovery import get_running_containers, get_containers_using_volumes
from .container_operations import (
    stop_containers_using_volumes, 
    stop_all_containers,
    log_container_operation
)
from .compose_manager import (
    restart_all_compose_services,
    restart_containers_using_volumes
)

logger = logging.getLogger(__name__)


def safe_container_management(volume_names: List[str]) -> Tuple[bool, bool]:
    """
    Safely stop containers using specified volumes and prepare for restart.
    This is the main entry point for selective container management.
    
    Args:
        volume_names: List of volume names being backed up
        
    Returns:
        Tuple[bool, bool]: (stop_success, restart_success_placeholder)
    """
    stop_success = False
    
    try:
        logger.info("🐳 Starting selective container management...")
        logger.info(f"Target volumes: {volume_names}")
        
        # Stop only containers using the specified volumes
        stop_success = stop_containers_using_volumes(volume_names)
        log_container_operation("stop_selective", stop_success, f"volumes: {volume_names}")
        
        if stop_success:
            logger.info("✓ Selective container stop completed successfully")
        else:
            logger.error("✗ Selective container stop failed")
        
        return stop_success, False  # Restart happens in finally block
        
    except Exception as e:
        logger.error(f"Error in selective container management: {e}")
        log_container_operation("stop_selective", False, str(e))
        return stop_success, False


def safe_container_restart(volume_names: List[str] = None) -> dict:
    """
    Safely restart containers after backup operations.
    Uses selective restart if volume names provided, otherwise restarts all.
    
    Args:
        volume_names: Optional list of volume names for selective restart
        
    Returns:
        dict: Structured result with success status and details
    """
    try:
        if volume_names:
            logger.info(f"🐳 Restarting containers for volumes: {volume_names}")
            result = restart_containers_using_volumes(volume_names)
            log_container_operation("restart_selective", result["success"], result.get("message", ""))
        else:
            logger.info("🐳 Restarting all containers after backup operations")
            result = restart_all_compose_services()
            log_container_operation("restart_all", result["success"], result.get("message", ""))
        
        return result
        
    except Exception as e:
        error_msg = str(e)
        logger.error(f"Error restarting containers: {error_msg}")
        log_container_operation("restart_operation", False, error_msg)
        return {"success": False, "error": f"Exception during restart: {error_msg}"}


# Legacy compatibility functions
def safe_container_management_legacy() -> Tuple[bool, bool]:
    """
    Legacy container management function (stops all containers).
    Maintained for backward compatibility.
    """
    stop_success = False
    
    try:
        logger.info("🐳 Starting legacy container management (all containers)...")
        stop_success = stop_all_containers()
        log_container_operation("stop_all", stop_success)
        return stop_success, False
        
    except Exception as e:
        logger.error(f"Error in legacy container management: {e}")
        return stop_success, False


if __name__ == "__main__":
    # Quick test if run directly
    logging.basicConfig(level=logging.INFO)
    
    print("=== Container Manager Test ===")
    
    # Test discovery
    containers = get_running_containers()
    print(f"Running containers: {len(containers)}")
    
    # Test selective management
    test_volumes = ["n8n_n8n_data"]
    print(f"Testing selective management with volumes: {test_volumes}")
    
    stop_success, _ = safe_container_management(test_volumes)
    print(f"Selective stop result: {stop_success}")
    
    if stop_success:
        restart_result = safe_container_restart(test_volumes)
        print(f"Selective restart result: {restart_result['success']}")
    
    print("Container manager module loaded successfully")