#!/usr/bin/env python3
"""
File splitting module for VPS backup system.
Handles splitting large archives to avoid GitHub size limits.
"""

import os
import glob
import subprocess
import logging
from typing import List

logger = logging.getLogger(__name__)


def check_and_split_large_archive(archive_path: str, config: dict = None) -> List[str]:
    """
    Check if archive needs splitting and split if necessary.
    
    Args:
        archive_path: Path to the tar.gz archive
        config: Optional configuration dictionary
        
    Returns:
        List of file paths (single file if no split needed, multiple if split)
        
    Notes:
        - Default 60MB limit accounts for ~34% encryption overhead
        - 60MB unencrypted → ~80MB encrypted (safely under GitHub's 100MB limit)
        
    Raises:
        Exception: If splitting fails
    """
    try:
        # Get configurable size limit
        from .config_loader import get_performance_settings
        perf_settings = get_performance_settings(config)
        size_limit_mb = perf_settings['file_split_limit_mb']
        
        # Check file size
        size_mb = os.path.getsize(archive_path) / (1024 * 1024)
        logger.info(f"Archive size: {size_mb:.1f}MB")
        
        if size_mb <= size_limit_mb:
            logger.info(f"Archive under {size_limit_mb}MB limit (encrypted will be ~{size_mb * 1.34:.1f}MB) - no splitting needed")
            return [archive_path]
        
        logger.info(f"Archive exceeds {size_limit_mb}MB - splitting into {size_limit_mb}MB parts (accounting for encryption overhead)...")
        
        # Generate split file prefix
        archive_dir = os.path.dirname(archive_path)
        base_name = os.path.splitext(os.path.splitext(os.path.basename(archive_path))[0])[0]
        split_prefix = os.path.join(archive_dir, f"{base_name}_part_")
        
        # Use Unix split command for reliable splitting
        split_cmd = ['split', '-b', f'{size_limit_mb}M', archive_path, split_prefix]
        result = subprocess.run(split_cmd, capture_output=True, text=True, check=True)
        
        # Find all split parts
        split_files = sorted(glob.glob(f"{split_prefix}*"))
        
        if not split_files:
            raise Exception("No split files found after splitting")
        
        logger.info(f"Successfully split into {len(split_files)} parts:")
        for i, part in enumerate(split_files, 1):
            part_size = os.path.getsize(part) / (1024 * 1024)
            encrypted_estimate = part_size * 1.34
            logger.info(f"  Part {i}: {os.path.basename(part)} ({part_size:.1f}MB → ~{encrypted_estimate:.1f}MB encrypted)")
        
        return split_files
        
    except subprocess.CalledProcessError as e:
        raise Exception(f"Split command failed: {e.stderr}") from e
    except Exception as e:
        raise Exception(f"Error splitting archive: {e}") from e


def get_archive_size_info(archive_path: str, config: dict = None) -> dict:
    """
    Get size information about an archive file.
    
    Args:
        archive_path: Path to archive file
        config: Optional configuration dictionary
        
    Returns:
        dict: Size information including MB and estimated encrypted size
    """
    try:
        if not os.path.exists(archive_path):
            return {"error": "File not found"}
        
        # Get configurable size limit
        from .config_loader import get_performance_settings
        perf_settings = get_performance_settings(config)
        size_limit_mb = perf_settings['file_split_limit_mb']
        
        size_bytes = os.path.getsize(archive_path)
        size_mb = size_bytes / (1024 * 1024)
        encrypted_estimate_mb = size_mb * 1.34  # 34% encryption overhead
        
        return {
            "size_bytes": size_bytes,
            "size_mb": round(size_mb, 2),
            "encrypted_estimate_mb": round(encrypted_estimate_mb, 2),
            "needs_splitting": size_mb > size_limit_mb,
            "within_github_limit": encrypted_estimate_mb <= 100
        }
        
    except Exception as e:
        logger.error(f"Error getting archive size info: {e}")
        return {"error": str(e)}