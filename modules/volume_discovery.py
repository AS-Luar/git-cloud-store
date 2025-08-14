#!/usr/bin/env python3
"""
Docker volume discovery and system introspection for VPS backup system.
Handles volume scanning, size calculation, and configuration suggestions.
"""

import subprocess
import logging
import os
import re
from typing import List, Dict, Tuple, Optional
from dataclasses import dataclass


# Configure logger
logger = logging.getLogger(__name__)


@dataclass
class VolumeInfo:
    """Information about a discovered Docker volume."""
    name: str
    size_mb: float
    driver: str
    scope: str
    in_config: bool = False


class VolumeDiscoveryError(Exception):
    """Raised when volume discovery operations fail."""
    pass


def discover_all_volumes() -> List[VolumeInfo]:
    """
    Discover all Docker volumes with detailed information.
    
    Returns:
        List of VolumeInfo objects containing volume details
        
    Raises:
        VolumeDiscoveryError: If Docker commands fail or return invalid data
    """
    try:
        # Get basic volume list with details
        volumes = _get_volume_list_with_details()
        
        # Get volume sizes using docker system df
        volume_sizes = _get_volume_sizes()
        
        # Combine information
        volume_infos = []
        for volume in volumes:
            name = volume['name']
            size_mb = volume_sizes.get(name, 0.0)
            
            volume_info = VolumeInfo(
                name=name,
                size_mb=size_mb,
                driver=volume.get('driver', 'local'),
                scope=volume.get('scope', 'local')
            )
            volume_infos.append(volume_info)
        
        logger.info(f"Discovered {len(volume_infos)} Docker volumes")
        return volume_infos
        
    except Exception as e:
        raise VolumeDiscoveryError(f"Failed to discover Docker volumes: {e}") from e


def _get_volume_list_with_details() -> List[Dict[str, str]]:
    """
    Get Docker volume list with driver and scope information.
    
    Returns:
        List of dictionaries containing volume metadata
        
    Raises:
        VolumeDiscoveryError: If docker volume ls command fails
    """
    try:
        # Use docker volume ls with JSON format for detailed info
        cmd = ['docker', 'volume', 'ls', '--format', 'json']
        result = subprocess.run(cmd, capture_output=True, text=True, check=True)
        
        volumes = []
        for line in result.stdout.strip().split('\n'):
            if line.strip():
                try:
                    import json
                    volume_data = json.loads(line)
                    volumes.append({
                        'name': volume_data.get('Name', ''),
                        'driver': volume_data.get('Driver', 'local'),
                        'scope': volume_data.get('Scope', 'local')
                    })
                except json.JSONDecodeError:
                    logger.warning(f"Failed to parse volume JSON: {line}")
                    continue
        
        return volumes
        
    except subprocess.CalledProcessError as e:
        raise VolumeDiscoveryError(f"Docker volume ls command failed: {e.stderr}") from e
    except FileNotFoundError:
        raise VolumeDiscoveryError("Docker command not found. Is Docker installed?") from None


def _get_volume_sizes() -> Dict[str, float]:
    """
    Get volume sizes using docker system df -v command.
    
    Returns:
        Dictionary mapping volume names to sizes in MB
        
    Raises:
        VolumeDiscoveryError: If docker system df command fails
    """
    try:
        cmd = ['docker', 'system', 'df', '-v']
        result = subprocess.run(cmd, capture_output=True, text=True, check=True)
        
        volume_sizes = {}
        lines = result.stdout.strip().split('\n')
        
        # Find the VOLUMES section and parse it
        in_volumes_section = False
        for line in lines:
            line = line.strip()
            if line.startswith('VOLUME NAME'):
                in_volumes_section = True
                continue
            elif in_volumes_section and line and not line.startswith('Local Volumes space usage:'):
                # Parse volume line: "volume_name    size"
                parts = line.split()
                if len(parts) >= 2:
                    volume_name = parts[0]
                    size_str = parts[-1]  # Size is usually the last column
                    
                    # Parse size string (e.g., "1.5MB", "150kB", "2.1GB")
                    size_mb = _parse_size_to_mb(size_str)
                    volume_sizes[volume_name] = size_mb
            elif in_volumes_section and (line.startswith('Local Volumes space usage:') or not line):
                # End of volumes section
                break
        
        return volume_sizes
        
    except subprocess.CalledProcessError as e:
        logger.warning(f"Failed to get volume sizes: {e.stderr}")
        return {}  # Return empty dict if size detection fails
    except Exception as e:
        logger.warning(f"Error parsing volume sizes: {e}")
        return {}


def _parse_size_to_mb(size_str: str) -> float:
    """
    Parse Docker size string to MB.
    
    Args:
        size_str: Size string like "1.5MB", "150kB", "2.1GB"
        
    Returns:
        Size in MB as float
    """
    try:
        if not size_str or size_str == '0B':
            return 0.0
        
        # Remove any whitespace and convert to uppercase
        size_str = size_str.strip().upper()
        
        # Extract number and unit
        import re
        match = re.match(r'^([0-9.]+)\s*([A-Z]*)B?$', size_str)
        if not match:
            logger.warning(f"Could not parse size string: {size_str}")
            return 0.0
        
        number = float(match.group(1))
        unit = match.group(2) or 'B'
        
        # Convert to MB
        conversions = {
            'B': 1 / (1024 * 1024),  # Bytes to MB
            'K': 1 / 1024,           # KB to MB
            'M': 1,                  # MB to MB
            'G': 1024,               # GB to MB
            'T': 1024 * 1024         # TB to MB
        }
        
        multiplier = conversions.get(unit, 1)
        return round(number * multiplier, 2)
        
    except (ValueError, AttributeError) as e:
        logger.warning(f"Error parsing size '{size_str}': {e}")
        return 0.0


def compare_with_config(discovered_volumes: List[VolumeInfo], 
                       configured_volumes: List[str]) -> Tuple[List[VolumeInfo], List[str]]:
    """
    Compare discovered volumes with configuration.
    
    Args:
        discovered_volumes: List of discovered VolumeInfo objects
        configured_volumes: List of volume names from config.yml
        
    Returns:
        Tuple of (new_volumes, missing_volumes)
        - new_volumes: VolumeInfo objects not in config
        - missing_volumes: Volume names in config but not discovered
    """
    # Mark which volumes are in config
    for volume in discovered_volumes:
        volume.in_config = volume.name in configured_volumes
    
    # Find new volumes (discovered but not in config)
    new_volumes = [v for v in discovered_volumes if not v.in_config]
    
    # Find missing volumes (in config but not discovered)
    discovered_names = {v.name for v in discovered_volumes}
    missing_volumes = [name for name in configured_volumes if name not in discovered_names]
    
    return new_volumes, missing_volumes


def generate_config_suggestions(new_volumes: List[VolumeInfo]) -> List[str]:
    """
    Generate YAML configuration suggestions for new volumes.
    
    Args:
        new_volumes: List of VolumeInfo objects for volumes not in config
        
    Returns:
        List of YAML comment strings to add to config.yml
    """
    if not new_volumes:
        return []
    
    suggestions = ["# Discovered volumes (uncomment to include):"]
    
    for volume in sorted(new_volumes, key=lambda v: v.size_mb, reverse=True):
        size_desc = f"~{volume.size_mb:.1f}MB" if volume.size_mb > 0 else "size unknown"
        suggestion = f"# - {volume.name:<30} # {size_desc}"
        suggestions.append(suggestion)
    
    return suggestions


def update_config_with_discovered_volumes(config_path: str, new_volumes: List[VolumeInfo]) -> bool:
    """
    Automatically add discovered volumes as comments to config.yml.
    Only adds volumes that don't already exist (commented or uncommented).
    
    Args:
        config_path: Path to config.yml file
        new_volumes: List of newly discovered volumes to add as comments
        
    Returns:
        bool: True if config was updated, False if no changes needed
    """
    if not new_volumes or not os.path.exists(config_path):
        return False
    
    try:
        # Read current config
        with open(config_path, 'r', encoding='utf-8') as f:
            lines = f.readlines()
        
        # Find existing volume references (commented and uncommented)
        existing_volumes = set()
        for line in lines:
            # Match both "  - volume_name" and "# - volume_name"
            match = re.search(r'^\s*#?\s*-\s+([a-zA-Z0-9_.-]+)', line.strip())
            if match:
                existing_volumes.add(match.group(1))
        
        # Filter out volumes that already exist
        volumes_to_add = [v for v in new_volumes if v.name not in existing_volumes]
        
        if not volumes_to_add:
            logger.info("All discovered volumes already exist in config (commented or uncommented)")
            return False
        
        # Find the docker_volumes section
        docker_volumes_line = -1
        for i, line in enumerate(lines):
            if line.strip().startswith('docker_volumes:'):
                docker_volumes_line = i
                break
        
        if docker_volumes_line == -1:
            logger.error("Could not find docker_volumes section in config.yml")
            return False
        
        # Find the end of the docker_volumes section
        insert_line = docker_volumes_line + 1
        for i in range(docker_volumes_line + 1, len(lines)):
            line = lines[i].strip()
            if line and not line.startswith('#') and not line.startswith('-') and not line.startswith(' '):
                # Found next section
                insert_line = i
                break
            if line.startswith('-') or line.startswith('# -'):
                # Still in docker_volumes section
                insert_line = i + 1
        
        # Generate comment lines for new volumes
        comment_lines = []
        if insert_line > docker_volumes_line + 1:
            # Add separator if there are existing volumes
            comment_lines.append("\n# Auto-discovered volumes (uncomment to include):\n")
        
        for volume in sorted(volumes_to_add, key=lambda v: v.size_mb, reverse=True):
            size_desc = f"~{volume.size_mb:.1f}MB" if volume.size_mb > 0 else "size unknown"
            comment_lines.append(f"# - {volume.name:<30} # {size_desc}\n")
        
        # Insert comment lines
        lines[insert_line:insert_line] = comment_lines
        
        # Write back to file
        with open(config_path, 'w', encoding='utf-8') as f:
            f.writelines(lines)
        
        logger.info(f"Added {len(volumes_to_add)} discovered volumes as comments to config.yml")
        return True
        
    except Exception as e:
        logger.error(f"Failed to update config with discovered volumes: {e}")
        return False


def print_discovery_report(discovered_volumes: List[VolumeInfo], 
                          configured_volumes: List[str]) -> None:
    """
    Print a formatted discovery report to console.
    
    Args:
        discovered_volumes: List of discovered VolumeInfo objects
        configured_volumes: List of volume names from config
    """
    new_volumes, missing_volumes = compare_with_config(discovered_volumes, configured_volumes)
    
    print("\n=== Docker Volume Discovery Report ===")
    print(f"Total volumes discovered: {len(discovered_volumes)}")
    print(f"Configured volumes: {len(configured_volumes)}")
    print(f"New volumes found: {len(new_volumes)}")
    print(f"Missing volumes: {len(missing_volumes)}")
    
    if discovered_volumes:
        print(f"\n{'Volume Name':<30} {'Size':<10} {'Status':<12}")
        print("-" * 55)
        
        for volume in sorted(discovered_volumes, key=lambda v: v.size_mb, reverse=True):
            size_str = f"{volume.size_mb:.1f}MB" if volume.size_mb > 0 else "unknown"
            status = "configured" if volume.in_config else "new"
            print(f"{volume.name:<30} {size_str:<10} {status:<12}")
    
    if missing_volumes:
        print(f"\n⚠️  Volumes in config but not found:")
        for volume in missing_volumes:
            print(f"   - {volume}")
    
    if new_volumes:
        print(f"\n💡 Suggested additions to config.yml:")
        suggestions = generate_config_suggestions(new_volumes)
        for suggestion in suggestions:
            print(f"   {suggestion}")


if __name__ == "__main__":
    # Quick test when run directly
    try:
        print("Discovering Docker volumes...")
        volumes = discover_all_volumes()
        
        # Mock configuration for demo
        mock_config = ["n8n_n8n_data"]
        
        print_discovery_report(volumes, mock_config)
        
    except VolumeDiscoveryError as e:
        print(f"✗ Volume discovery failed: {e}")
    except Exception as e:
        print(f"✗ Unexpected error: {e}")