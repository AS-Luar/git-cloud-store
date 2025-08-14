#!/usr/bin/env python3
"""Container discovery utilities for VPS backup system."""

import subprocess
import json
import logging
from typing import List

logger = logging.getLogger(__name__)


def get_running_containers() -> List[str]:
    """
    Get list of currently running Docker containers.
    
    Returns:
        List of container IDs that are currently running
    """
    try:
        result = subprocess.run(
            ['docker', 'ps', '-q'],
            capture_output=True, text=True, check=True
        )
        containers = [cid.strip() for cid in result.stdout.split('\n') if cid.strip()]
        logger.info(f"Found {len(containers)} running containers")
        return containers
        
    except subprocess.CalledProcessError as e:
        logger.error(f"Failed to get running containers: {e.stderr}")
        return []
    except Exception as e:
        logger.error(f"Error getting running containers: {e}")
        return []


def get_containers_using_volumes(volume_names: List[str]) -> List[str]:
    """
    Find containers that are currently using the specified volumes.
    
    Args:
        volume_names: List of volume names to check
        
    Returns:
        List of container IDs using any of the specified volumes
    """
    try:
        if not volume_names:
            logger.info("No volumes specified, no containers to find")
            return []
        
        logger.info(f"Finding containers using volumes: {volume_names}")
        
        # Get detailed container information in JSON format
        result = subprocess.run(
            ['docker', 'ps', '--format', 'json'],
            capture_output=True, text=True, check=True
        )
        
        if result.returncode != 0:
            logger.error("Failed to get container information")
            return []
        
        relevant_containers = []
        
        for line in result.stdout.strip().split('\n'):
            if not line:
                continue
                
            try:
                container_info = json.loads(line)
                container_id = container_info.get('ID', '')
                container_name = container_info.get('Names', 'unknown')
                
                # Get detailed volume information for this container
                inspect_result = subprocess.run(
                    ['docker', 'inspect', container_id],
                    capture_output=True, text=True, check=True
                )
                
                if inspect_result.returncode == 0:
                    inspect_data = json.loads(inspect_result.stdout)[0]
                    mounts = inspect_data.get('Mounts', [])
                    
                    # Check if container uses any of our target volumes
                    container_volumes = []
                    for mount in mounts:
                        if mount.get('Type') == 'volume':
                            volume_name = mount.get('Name', '')
                            container_volumes.append(volume_name)
                            
                            if volume_name in volume_names:
                                relevant_containers.append(container_id)
                                logger.info(f"  ✓ Container {container_name} ({container_id}) uses volume: {volume_name}")
                                break
                    
                    if container_id not in relevant_containers and container_volumes:
                        logger.debug(f"  - Container {container_name} uses different volumes: {container_volumes}")
                
            except json.JSONDecodeError as e:
                logger.warning(f"Failed to parse container JSON: {e}")
                continue
            except Exception as e:
                logger.warning(f"Error inspecting container: {e}")
                continue
        
        logger.info(f"Found {len(relevant_containers)} containers using target volumes")
        return relevant_containers
        
    except subprocess.CalledProcessError as e:
        logger.error(f"Failed to find containers using volumes: {e.stderr}")
        return []
    except Exception as e:
        logger.error(f"Error finding containers using volumes: {e}")
        return []


def get_container_info(container_id: str) -> dict:
    """
    Get detailed information about a specific container.
    
    Args:
        container_id: Container ID to inspect
        
    Returns:
        dict: Container information or empty dict if failed
    """
    try:
        result = subprocess.run(
            ['docker', 'inspect', container_id],
            capture_output=True, text=True, check=True
        )
        
        if result.returncode == 0:
            return json.loads(result.stdout)[0]
        else:
            logger.error(f"Failed to inspect container {container_id}")
            return {}
            
    except Exception as e:
        logger.error(f"Error getting container info for {container_id}: {e}")
        return {}


if __name__ == "__main__":
    # Quick test if run directly
    logging.basicConfig(level=logging.INFO)
    
    print("=== Container Discovery Test ===")
    containers = get_running_containers()
    print(f"Running containers: {len(containers)}")
    
    if containers:
        print("Testing volume discovery...")
        test_volumes = ["n8n_n8n_data"]
        using_volumes = get_containers_using_volumes(test_volumes)
        print(f"Containers using {test_volumes}: {len(using_volumes)}")