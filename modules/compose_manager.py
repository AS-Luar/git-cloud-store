#!/usr/bin/env python3
"""Docker-compose management utilities for VPS backup system."""

import subprocess
import os
import logging
from typing import List, Dict

logger = logging.getLogger(__name__)


def get_compose_directories(config: Dict = None) -> List[str]:
    """
    Get list of docker-compose directories from configuration.
    Centralized path management following code standards.
    
    Args:
        config: Optional configuration dictionary
    
    Returns:
        List of docker-compose directory paths
    """
    from .config_loader import get_docker_base_path
    base_docker_path = get_docker_base_path(config)
    
    # Use default services - this function is mainly for fallback restart scenarios
    # Normal operations use volume-based container discovery instead
    compose_services = [
        "n8n",
        "whatsapp-evolution-v1", 
        "whatsapp-evolution-v2",
    ]
    
    return [os.path.join(base_docker_path, service) for service in compose_services]


def docker_compose_up(compose_dir: str, config: Dict = None) -> dict:
    """
    Run 'docker-compose up -d' in the specified directory.
    
    Args:
        compose_dir: Directory containing docker-compose.yml
        config: Optional configuration dictionary
        
    Returns:
        dict: Structured result with success status and error details
    """
    try:
        # Get configurable timeout
        from .config_loader import get_performance_settings
        perf_settings = get_performance_settings(config)
        docker_timeout = perf_settings['docker_timeout_seconds']
        
        result = subprocess.run(
            ['docker-compose', 'up', '-d'],
            cwd=compose_dir,
            capture_output=True, text=True, timeout=docker_timeout
        )
        
        if result.returncode == 0:
            return {"success": True, "output": result.stdout.strip()}
        else:
            error_msg = result.stderr.strip() or "Unknown error"
            logger.error(f"docker-compose up failed in {compose_dir}: {error_msg}")
            return {"success": False, "error": f"Command failed: {error_msg}"}
            
    except subprocess.TimeoutExpired:
        error_msg = f"Operation timed out after {docker_timeout} seconds"
        logger.error(f"docker-compose up timed out in {compose_dir}")
        return {"success": False, "error": error_msg}
    except Exception as e:
        error_msg = str(e)
        logger.error(f"Error running docker-compose up in {compose_dir}: {error_msg}")
        return {"success": False, "error": f"Exception: {error_msg}"}


def restart_all_compose_services(config: Dict = None) -> dict:
    """
    Restart all docker-compose services that were configured.
    
    Args:
        config: Optional configuration dictionary
    
    Returns:
        dict: Structured result with success status and details
    """
    compose_dirs = get_compose_directories(config)
    
    success_count = 0
    total_found = 0
    failed_services = []
    
    logger.info("Restarting docker-compose services...")
    
    for compose_dir in compose_dirs:
        expanded_dir = os.path.expanduser(compose_dir)
        compose_file = os.path.join(expanded_dir, "docker-compose.yml")
        
        if os.path.exists(compose_file):
            total_found += 1
            service_name = os.path.basename(compose_dir)
            logger.info(f"  - Restarting services in: {compose_dir}")
            
            result = docker_compose_up(expanded_dir, config)
            if result["success"]:
                success_count += 1
                logger.info(f"    ✓ Successfully started services in {compose_dir}")
            else:
                failed_services.append(service_name)
                logger.error(f"    ✗ Failed to start services in {compose_dir}: {result['error']}")
        else:
            logger.debug(f"  - No docker-compose.yml found in: {compose_dir}")
    
    if total_found == 0:
        logger.warning("No docker-compose.yml files found in configured directories")
        return {"success": True, "message": "No services configured", "details": {"found": 0, "started": 0}}
    
    success = success_count == total_found
    logger.info(f"Container restart summary: {success_count}/{total_found} services restarted successfully")
    
    return {
        "success": success,
        "message": f"Restarted {success_count}/{total_found} services",
        "details": {
            "total_found": total_found,
            "success_count": success_count,
            "failed_services": failed_services
        }
    }


def restart_containers_using_volumes(volume_names: List[str], config: Dict = None) -> dict:
    """
    Restart only containers that use the specified volumes.
    This provides surgical precision instead of restarting all services.
    
    Args:
        volume_names: List of volume names that were backed up
        config: Optional configuration dictionary
        
    Returns:
        dict: Structured result with success status and details
    """
    try:
        if not volume_names:
            logger.info("No volumes specified - nothing to restart")
            return {"success": True, "message": "No volumes to restart containers for"}
        
        logger.info(f"🐳 Restarting containers using volumes: {volume_names}")
        
        # Get configurable Docker base path
        from .config_loader import get_docker_base_path
        docker_base_path = get_docker_base_path(config)
        
        # Map volumes to likely compose services based on volume naming patterns
        compose_services = []
        for volume_name in volume_names:
            if "n8n" in volume_name.lower():
                compose_services.append(os.path.join(docker_base_path, "n8n"))
            elif "whatsapp" in volume_name.lower() and "v1" in volume_name.lower():
                compose_services.append(os.path.join(docker_base_path, "whatsapp-evolution-v1"))
            elif "whatsapp" in volume_name.lower() and "v2" in volume_name.lower():
                compose_services.append(os.path.join(docker_base_path, "whatsapp-evolution-v2"))
        
        if not compose_services:
            logger.warning("No compose services identified for volumes - using fallback restart")
            return restart_all_compose_services(config)
        
        # Remove duplicates while preserving order
        compose_services = list(dict.fromkeys(compose_services))
        
        # Restart only the identified services
        success_count = 0
        failed_services = []
        
        for compose_dir in compose_services:
            expanded_dir = os.path.expanduser(compose_dir)
            compose_file = os.path.join(expanded_dir, "docker-compose.yml")
            
            if os.path.exists(compose_file):
                service_name = os.path.basename(compose_dir.rstrip('/'))
                logger.info(f"  - Restarting {service_name} service...")
                
                result = docker_compose_up(expanded_dir, config)
                if result["success"]:
                    success_count += 1
                    logger.info(f"    ✓ Successfully restarted {service_name}")
                else:
                    failed_services.append(service_name)
                    logger.error(f"    ✗ Failed to restart {service_name}: {result['error']}")
        
        total_services = len(compose_services)
        success = success_count == total_services
        
        return {
            "success": success,
            "message": f"Restarted {success_count}/{total_services} relevant services",
            "details": {
                "total_services": total_services,
                "success_count": success_count,
                "failed_services": failed_services,
                "volume_names": volume_names
            }
        }
        
    except Exception as e:
        error_msg = str(e)
        logger.error(f"Error restarting containers for volumes: {error_msg}")
        return {"success": False, "error": f"Exception during selective restart: {error_msg}"}


if __name__ == "__main__":
    # Quick test if run directly
    logging.basicConfig(level=logging.INFO)
    
    print("=== Compose Manager Test ===")
    dirs = get_compose_directories()
    print(f"Compose directories: {len(dirs)}")
    
    for directory in dirs:
        expanded = os.path.expanduser(directory)
        exists = os.path.exists(os.path.join(expanded, "docker-compose.yml"))
        print(f"  {directory}: {'✓' if exists else '✗'}")
        
    print("Compose manager module loaded successfully")