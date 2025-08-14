#!/usr/bin/env python3
"""
Configuration loader for VPS backup system.
Handles YAML configuration parsing, validation, and error management.
"""

import os
import logging
from pathlib import Path
from typing import Dict, List, Any, Optional

import yaml
from dotenv import load_dotenv


# Configure logger
logger = logging.getLogger(__name__)


class ConfigurationError(Exception):
    """Raised when configuration loading or validation fails."""
    pass


def load_environment_variables(project_root: Optional[Path] = None) -> bool:
    """
    Load environment variables from .env file if it exists.
    
    Args:
        project_root: Path to project root directory. If None, auto-detected.
        
    Returns:
        bool: True if .env file was loaded, False if not found
        
    Notes:
        - .env variables override existing environment variables
        - Missing .env file is not an error (production deployment pattern)
        - Malformed .env files are logged as warnings but don't stop execution
    """
    try:
        if project_root is None:
            project_root = Path(__file__).parent.parent
            
        env_file = project_root / ".env"
        
        if env_file.exists():
            logger.debug(f"Loading environment variables from {env_file}")
            # override=True means .env values take precedence over existing environment
            success = load_dotenv(env_file, override=True)
            
            if success:
                logger.info("Environment variables loaded from .env file")
                return True
            else:
                logger.warning("Failed to parse .env file - may be malformed")
                return False
        else:
            logger.debug("No .env file found - using system environment variables")
            return False
            
    except Exception as e:
        logger.warning(f"Error loading .env file: {e}. Continuing with system environment.")
        return False


def load_config(config_path: Optional[str] = None) -> Dict[str, Any]:
    """
    Load environment variables and validate YAML configuration file.
    
    Args:
        config_path: Path to config.yml file. If None, looks for config.yml
                    in the same directory as this module's parent.
    
    Returns:
        Dict containing parsed configuration data
        
    Raises:
        ConfigurationError: If config file is missing, invalid, or malformed
        FileNotFoundError: If config file doesn't exist
        yaml.YAMLError: If YAML parsing fails
        
    Notes:
        - Automatically loads .env file before parsing YAML configuration
        - .env variables override system environment variables
        - Missing .env file is acceptable (production deployment pattern)
    """
    # Step 1: Load environment variables from .env file if present
    project_root = Path(__file__).parent.parent
    load_environment_variables(project_root)
    
    # Step 2: Load and validate YAML configuration
    if config_path is None:
        config_path = project_root / "config.yml"
    
    config_path = Path(config_path)
    
    if not config_path.exists():
        raise FileNotFoundError(f"Configuration file not found: {config_path}")
    
    try:
        with open(config_path, 'r', encoding='utf-8') as f:
            config = yaml.safe_load(f)
            
        if config is None:
            raise ConfigurationError(f"Configuration file is empty: {config_path}")
            
        # Validate configuration structure
        validated_config = validate_config(config)
        
        logger.info(f"Configuration loaded successfully from {config_path}")
        return validated_config
        
    except yaml.YAMLError as e:
        raise yaml.YAMLError(f"Failed to parse YAML configuration: {e}") from e
    except Exception as e:
        raise ConfigurationError(f"Error loading configuration: {e}") from e


def validate_config(config: Dict[str, Any]) -> Dict[str, Any]:
    """
    Validate configuration structure and provide defaults.
    
    Args:
        config: Raw configuration dictionary from YAML
        
    Returns:
        Dict containing validated configuration with defaults applied
        
    Raises:
        ConfigurationError: If required sections are missing or invalid
    """
    validated = {}
    
    # Docker volumes (required)
    if 'docker_volumes' not in config:
        raise ConfigurationError("Missing required section: docker_volumes")
    
    docker_volumes = config.get('docker_volumes', [])
    if not isinstance(docker_volumes, list):
        raise ConfigurationError("docker_volumes must be a list")
    
    validated['docker_volumes'] = docker_volumes
    
    # Home paths (required)
    if 'home_paths' not in config:
        raise ConfigurationError("Missing required section: home_paths")
    
    home_paths = config.get('home_paths', [])
    if not isinstance(home_paths, list):
        raise ConfigurationError("home_paths must be a list")
    
    validated['home_paths'] = home_paths
    
    # GitHub settings (required)
    github_config = config.get('github', {})
    if not isinstance(github_config, dict):
        raise ConfigurationError("github section must be a dictionary")
    
    required_github_fields = ['repo', 'branch', 'commit_message']
    for field in required_github_fields:
        if field not in github_config:
            raise ConfigurationError(f"Missing required github field: {field}")
    
    validated['github'] = github_config
    
    # Settings with defaults
    settings = config.get('settings', {})
    if not isinstance(settings, dict):
        raise ConfigurationError("settings section must be a dictionary")
    
    # Apply default settings
    default_settings = {
        'encryption_key_env': 'BACKUP_ENCRYPTION_KEY',
        'temp_dir': '/tmp/vps-backup',
        'max_archive_size_mb': 400,
        'compression_level': 6
    }
    
    validated_settings = {**default_settings, **settings}
    validated['settings'] = validated_settings
    
    logger.debug(f"Configuration validated: {len(validated['docker_volumes'])} volumes, "
                f"{len(validated['home_paths'])} home paths")
    
    return validated


def get_docker_volumes(config: Dict[str, Any]) -> List[str]:
    """
    Extract Docker volumes list from configuration.
    
    Args:
        config: Validated configuration dictionary
        
    Returns:
        List of Docker volume names to backup
    """
    return config.get('docker_volumes', [])


def get_home_paths(config: Dict[str, Any]) -> List[str]:
    """
    Extract home directory paths from configuration.
    
    Args:
        config: Validated configuration dictionary
        
    Returns:
        List of home directory paths to backup
    """
    return config.get('home_paths', [])


def get_github_config(config: Dict[str, Any]) -> Dict[str, str]:
    """
    Extract GitHub configuration from config.
    
    Args:
        config: Validated configuration dictionary
        
    Returns:
        Dictionary containing GitHub repo, branch, and commit message template
    """
    return config.get('github', {})


def get_settings(config: Dict[str, Any]) -> Dict[str, Any]:
    """
    Extract backup settings from configuration.
    
    Args:
        config: Validated configuration dictionary
        
    Returns:
        Dictionary containing backup settings and limits
    """
    return config.get('settings', {})


def expand_home_paths(paths: List[str]) -> List[str]:
    """
    Expand ~ and environment variables in home paths.
    
    Args:
        paths: List of paths that may contain ~ or environment variables
        
    Returns:
        List of fully expanded absolute paths
    """
    expanded = []
    for path in paths:
        expanded_path = os.path.expanduser(os.path.expandvars(path))
        expanded.append(expanded_path)
    
    return expanded


def get_backup_base_directory(config: Optional[Dict[str, Any]] = None) -> str:
    """
    Get backup base directory with environment variable override.
    Priority: ENV > config.yml > legacy default
    
    Args:
        config: Optional configuration dictionary
    
    Returns:
        str: Backup base directory path
    """
    # Priority 1: Environment variable
    env_path = os.environ.get('BACKUP_BASE_DIRECTORY')
    if env_path:
        return os.path.expanduser(env_path)
    
    # Priority 2: Config file
    if config:
        config_path = config.get('backup', {}).get('base_directory')
        if config_path:
            return os.path.expanduser(config_path)
    
    # Priority 3: Legacy fallback
    return os.path.expanduser('~/.backups')


def get_backup_subdirectory_names(config: Optional[Dict[str, Any]] = None) -> Dict[str, str]:
    """
    Get configurable backup subdirectory names.
    
    Args:
        config: Optional configuration dictionary
    
    Returns:
        dict: Mapping of subdirectory types to names
    """
    # Get defaults from config if available
    defaults = {'current': 'current', 'last': 'last'}
    if config:
        subdirs = config.get('backup', {}).get('subdirectories', {})
        defaults['current'] = subdirs.get('current', 'current')
        defaults['last'] = subdirs.get('archive', 'last')  # 'archive' maps to 'last'
    
    return {
        'current': os.environ.get('BACKUP_CURRENT_DIR', defaults['current']),
        'last': os.environ.get('BACKUP_ARCHIVE_DIR', defaults['last'])
    }


def get_performance_settings(config: Optional[Dict[str, Any]] = None) -> Dict[str, int]:
    """
    Get performance-related settings with environment overrides.
    
    Args:
        config: Optional configuration dictionary
    
    Returns:
        dict: Performance configuration values
    """
    # Get defaults from config if available
    defaults = {
        'git_pack_threshold_mb': 50,
        'file_split_limit_mb': 60,
        'docker_timeout_seconds': 120,
        'container_stop_timeout': 60,
        'git_timeout_seconds': 30
    }
    
    if config:
        perf_config = config.get('performance', {})
        defaults.update({k: v for k, v in perf_config.items() if k in defaults})
    
    return {
        'git_pack_threshold_mb': int(os.environ.get('GIT_PACK_THRESHOLD_MB', str(defaults['git_pack_threshold_mb']))),
        'file_split_limit_mb': int(os.environ.get('FILE_SPLIT_LIMIT_MB', str(defaults['file_split_limit_mb']))),
        'docker_timeout_seconds': int(os.environ.get('DOCKER_TIMEOUT_SECONDS', str(defaults['docker_timeout_seconds']))),
        'container_stop_timeout': int(os.environ.get('CONTAINER_STOP_TIMEOUT', str(defaults['container_stop_timeout']))),
        'git_timeout_seconds': int(os.environ.get('GIT_TIMEOUT_SECONDS', str(defaults['git_timeout_seconds'])))
    }


def get_docker_base_path(config: Optional[Dict[str, Any]] = None) -> str:
    """
    Get Docker base path with environment override.
    
    Args:
        config: Optional configuration dictionary
    
    Returns:
        str: Docker base path
    """
    # Priority 1: Environment variable
    env_path = os.environ.get('DOCKER_BASE_PATH')
    if env_path:
        return os.path.expanduser(env_path)
    
    # Priority 2: Config file
    if config:
        config_path = config.get('docker', {}).get('base_path')
        if config_path:
            return os.path.expanduser(config_path)
    
    # Priority 3: Legacy fallback
    return os.path.expanduser('~/Documents/Dev/Docker')


def get_github_repository_config(config: Optional[Dict[str, Any]] = None) -> Dict[str, str]:
    """
    Get GitHub repository configuration with environment overrides.
    
    Args:
        config: Optional configuration dictionary
        
    Returns:
        dict: GitHub repository configuration
    """
    # Default values
    defaults = {
        'repo': 'user/backup-repo',
        'branch': 'main', 
        'commit_message': 'Automated backup {timestamp}'
    }
    
    # Get values from config if available
    if config:
        github_config = config.get('github', {})
        defaults.update({k: v for k, v in github_config.items() if k in defaults})
    
    return {
        'repo': os.environ.get('GITHUB_REPO', defaults['repo']),
        'branch': os.environ.get('GITHUB_BRANCH', defaults['branch']),
        'commit_message': defaults['commit_message']  # Commit message not overrideable by env
    }


if __name__ == "__main__":
    # Quick test when run directly
    try:
        config = load_config()
        print(f"✓ Configuration loaded successfully")
        print(f"  Docker volumes: {len(get_docker_volumes(config))}")
        print(f"  Home paths: {len(get_home_paths(config))}")
        print(f"  GitHub repo: {get_github_config(config)['repo']}")
        
        # Test path expansion
        home_paths = get_home_paths(config)
        expanded_paths = expand_home_paths(home_paths)
        print(f"  Expanded paths: {expanded_paths[:2]}..." if expanded_paths else "  No paths")
        
    except Exception as e:
        print(f"✗ Configuration test failed: {e}")