#!/usr/bin/env python3
"""
GitHub management module for VPS backup system.
Handles all GitHub operations, git repository management, and history cleanup.
"""

import os
import glob
import subprocess
import logging
from datetime import datetime
from typing import List, Dict, Tuple

logger = logging.getLogger(__name__)








def check_git_pack_size(repo_path: str, threshold_mb: int = 50) -> bool:
    """
    Check if git pack size exceeds threshold.
    
    Args:
        repo_path: Path to git repository
        threshold_mb: Threshold in MB for cleanup trigger
        
    Returns:
        bool: True if pack size exceeds threshold
    """
    try:
        # Use configurable timeout (imported from config_loader)
        from .config_loader import get_performance_settings
        perf_settings = get_performance_settings()
        git_timeout = perf_settings['git_timeout_seconds']
        
        result = subprocess.run(
            ['git', 'count-objects', '-v'],
            cwd=repo_path, capture_output=True, text=True, timeout=git_timeout
        )
        
        if result.returncode != 0:
            return False
            
        for line in result.stdout.split('\n'):
            if line.startswith('size-pack:'):
                pack_size_bytes = int(line.split(':')[1].strip())
                pack_size_mb = pack_size_bytes / (1024 * 1024)
                logger.info(f"Git pack size: {pack_size_mb:.1f}MB (threshold: {threshold_mb}MB)")
                return pack_size_mb > threshold_mb
        
        return False
        
    except Exception as e:
        logger.warning(f"Could not check git pack size: {e}")
        return False


def cleanup_git_history_if_needed(repo_path: str) -> bool:
    """
    Clean git history using orphan branch strategy if pack size is large.
    
    Args:
        repo_path: Path to git repository
        
    Returns:
        bool: True if cleanup successful (or not needed)
    """
    try:
        logger.info("🧹 Cleaning git history to reduce pack size...")
        
        # Get current branch
        result = subprocess.run(
            ['git', 'branch', '--show-current'],
            cwd=repo_path, capture_output=True, text=True
        )
        current_branch = result.stdout.strip() if result.returncode == 0 else "main"
        orphan_branch = "backup-fresh"
        
        # Create orphan branch with fresh history
        subprocess.run(
            ['git', 'checkout', '--orphan', orphan_branch],
            cwd=repo_path, capture_output=True
        )
        
        # Clear index and add only encrypted files
        subprocess.run(
            ['git', 'rm', '-rf', '--cached', '.'],
            cwd=repo_path, capture_output=True
        )
        
        # Add .gitignore and current encrypted files
        gitignore_path = os.path.join(repo_path, '.gitignore')
        if os.path.exists(gitignore_path):
            subprocess.run(['git', 'add', '.gitignore'], cwd=repo_path, capture_output=True)
        
        encrypted_files = glob.glob(os.path.join(repo_path, '**', '*.encrypted'), recursive=True)
        for encrypted_file in encrypted_files:
            rel_path = os.path.relpath(encrypted_file, repo_path)
            subprocess.run(['git', 'add', rel_path], cwd=repo_path, capture_output=True)
        
        # Commit fresh history
        timestamp = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        subprocess.run(
            ['git', 'commit', '-m', f'Fresh backup history started {timestamp}'],
            cwd=repo_path, capture_output=True
        )
        
        # Replace old branch
        subprocess.run(['git', 'branch', '-D', current_branch], cwd=repo_path, capture_output=True)
        subprocess.run(['git', 'branch', '-m', orphan_branch, current_branch], cwd=repo_path, capture_output=True)
        
        logger.info("✅ Git history cleanup completed")
        return True
        
    except Exception as e:
        logger.error(f"Git history cleanup failed: {e}")
        return False


def push_with_history_management(encrypted_files: List[str], github_config: Dict[str, str],
                                config: Dict[str, str] = None) -> bool:
    """
    Push encrypted files to GitHub with automatic history management.
    Checks pack size and cleans history if needed before pushing.
    
    Args:
        encrypted_files: List of encrypted backup files
        github_config: GitHub configuration
        config: Optional configuration dictionary for performance settings
        
    Returns:
        bool: True if push successful
    """
    try:
        if not encrypted_files:
            logger.error("No encrypted files to push")
            return False
            
        backup_dir = os.path.dirname(encrypted_files[0])
        
        # Security check
        if not verify_security_before_push(backup_dir):
            return False
        
        # Change to backup directory
        original_cwd = os.getcwd()
        os.chdir(backup_dir)
        
        try:
            # Initialize git repo if needed
            if not os.path.exists('.git'):
                subprocess.run(['git', 'init'], capture_output=True)
                subprocess.run(['git', 'branch', '-M', github_config['branch']], capture_output=True)
                
                # Use HTTPS with token authentication
                github_token = os.environ.get('GITHUB_TOKEN')
                if github_token:
                    repo_url = f"https://{github_token}@github.com/{github_config['repo']}.git"
                else:
                    # Fallback to GitHub CLI authentication
                    repo_url = f"https://github.com/{github_config['repo']}.git"
                
                subprocess.run(['git', 'remote', 'add', 'origin', repo_url], capture_output=True)
            
            # Get performance settings for pack threshold
            from .config_loader import get_performance_settings
            perf_settings = get_performance_settings(config)
            threshold_mb = perf_settings['git_pack_threshold_mb']
            
            # Check pack size and clean history if needed
            if check_git_pack_size(backup_dir, threshold_mb):
                logger.info(f"Pack size exceeds {threshold_mb}MB - cleaning history before push")
                if not cleanup_git_history_if_needed(backup_dir):
                    logger.warning("History cleanup failed, continuing with large pack")
            
            # Add files
            for encrypted_file in encrypted_files:
                filename = os.path.basename(encrypted_file)
                subprocess.run(['git', 'add', filename], capture_output=True)
                logger.info(f"Added to git: {filename}")
            
            # Commit
            import getpass
            import socket
            
            timestamp = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
            user = getpass.getuser()
            machine = socket.gethostname()
            
            if len(encrypted_files) == 1:
                commit_msg = github_config['commit_message'].format(
                    timestamp=timestamp, user=user, machine=machine
                )
            else:
                commit_msg = f"Multi-part backup ({len(encrypted_files)} parts) - {user}@{machine} {timestamp}"
            
            subprocess.run(['git', 'commit', '-m', commit_msg], capture_output=True)
            
            # Pull any remote changes first to avoid conflicts
            branch = github_config['branch']
            logger.info(f"Pulling remote changes from {branch} branch...")
            pull_result = subprocess.run(['git', 'pull', 'origin', branch, '--rebase'], 
                                       capture_output=True, text=True)
            
            if pull_result.returncode != 0:
                logger.warning(f"Git pull failed/not needed: {pull_result.stderr}")
            
            # Push
            result = subprocess.run(['git', 'push', '-u', 'origin', branch], 
                                  capture_output=True, text=True)
            
            if result.returncode == 0:
                logger.info(f"🔒 SECURITY: All {len(encrypted_files)} encrypted parts pushed to GitHub")
                return True
            else:
                logger.error(f"Git push failed: {result.stderr}")
                return False
                
        finally:
            os.chdir(original_cwd)
            
    except Exception as e:
        logger.error(f"Error in push with history management: {e}")
        return False


# Main export function - replaces old push functions
def push_multiple_parts_to_github(encrypted_files: List[str], github_config: Dict[str, str], 
                                 config: Dict[str, str] = None) -> bool:
    """Push encrypted files with integrated history management."""
    return push_with_history_management(encrypted_files, github_config, config)


def verify_security_before_push(backup_dir: str) -> bool:
    """
    Verify no unencrypted files exist before GitHub push.
    
    Args:
        backup_dir: Directory to check for security violations
        
    Returns:
        bool: True if secure (no unencrypted files), False if violations found
    """
    try:
        # Check for unencrypted .tar.gz files
        tar_files = [f for f in os.listdir(backup_dir) if f.endswith('.tar.gz')]
        
        if tar_files:
            logger.error(f"🔒 SECURITY VIOLATION: Found unencrypted .tar.gz files: {tar_files}")
            logger.error("🔒 SECURITY: Cannot proceed with GitHub push")
            return False
        
        logger.info("🔒 SECURITY: No unencrypted files detected - safe to push")
        return True
        
    except Exception as e:
        logger.error(f"🔒 SECURITY: Error during security verification: {e}")
        return False