#!/usr/bin/env python3
"""
Deployment script for blaze-ai-stack.

Supports both local and remote (SSH) deployment with real-time feedback.
Configuration is read from .env file.
"""

import os
import sys
import argparse
import subprocess
from pathlib import Path
from typing import Optional, List
import paramiko
from paramiko import SSHClient, AutoAddPolicy
import select


def load_env_file(env_path: Path) -> dict:
    """Load environment variables from .env file."""
    env_vars = {}
    if env_path.exists():
        with open(env_path, 'r') as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith('#') and '=' in line:
                    key, value = line.split('=', 1)
                    key = key.strip()
                    value = value.strip().strip('"').strip("'")
                    env_vars[key] = value
    return env_vars


def get_env_var(env_vars: dict, key: str, default: Optional[str] = None) -> Optional[str]:
    """Get environment variable from dict or os.environ."""
    return env_vars.get(key) or os.environ.get(key, default)


def run_local_command(cmd: List[str], cwd: Optional[Path] = None) -> int:
    """Run command locally with real-time output."""
    print(f"🔧 Running: {' '.join(cmd)}")
    print()
    
    process = subprocess.Popen(
        cmd,
        cwd=cwd,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        bufsize=1
    )
    
    # Stream output in real-time
    for line in process.stdout:
        print(line, end='')
    
    process.wait()
    return process.returncode


def run_ssh_command(
    ssh_client: SSHClient,
    cmd: str,
    cwd: Optional[str] = None
) -> int:
    """Run command via SSH with real-time output."""
    print(f"🔧 Running on remote: {cmd}")
    if cwd:
        cmd = f"cd {cwd} && {cmd}"
    print()
    
    stdin, stdout, stderr = ssh_client.exec_command(cmd, get_pty=True)
    
    # Stream output in real-time
    while True:
        if stdout.channel.exit_status_ready():
            break
        
        if stdout.channel.recv_ready():
            data = stdout.channel.recv(1024).decode('utf-8', errors='ignore')
            if data:
                print(data, end='')
        
        if stderr.channel.recv_stderr_ready():
            data = stderr.channel.recv_stderr(1024).decode('utf-8', errors='ignore')
            if data:
                print(data, end='', file=sys.stderr)
    
    exit_status = stdout.channel.recv_exit_status()
    return exit_status


def connect_ssh(host: str, port: int, user: str, key_path: Optional[str] = None) -> SSHClient:
    """Connect to remote host via SSH."""
    print(f"🔌 Connecting to {user}@{host}:{port}...")
    
    client = SSHClient()
    client.set_missing_host_key_policy(AutoAddPolicy())
    
    try:
        if key_path:
            client.connect(
                hostname=host,
                port=port,
                username=user,
                key_filename=key_path,
                timeout=10
            )
        else:
            # Try password auth or default key
            client.connect(
                hostname=host,
                port=port,
                username=user,
                timeout=10
            )
        print("✅ Connected successfully")
        return client
    except Exception as e:
        print(f"❌ Failed to connect: {e}")
        sys.exit(1)


def deploy_remote(
    ssh_client: SSHClient,
    remote_path: str,
    services: List[str],
    rebuild: bool = False
) -> int:
    """Deploy services remotely via SSH."""
    print(f"📦 Deploying to remote path: {remote_path}")
    print()
    
    # Check if remote directory exists, create if needed
    cmd = f"test -d {remote_path} || mkdir -p {remote_path}"
    exit_code = run_ssh_command(ssh_client, cmd)
    if exit_code != 0:
        print(f"❌ Failed to access/create remote path: {remote_path}")
        return exit_code
    
    # Change to remote directory
    cmd = f"cd {remote_path} && pwd"
    exit_code = run_ssh_command(ssh_client, cmd)
    if exit_code != 0:
        print(f"❌ Failed to access remote path: {remote_path}")
        return exit_code
    
    # Pull latest changes (if git repo)
    print("📥 Pulling latest changes...")
    exit_code = run_ssh_command(ssh_client, "git pull", cwd=remote_path)
    if exit_code != 0:
        print("⚠️  Git pull failed (not a git repo or no changes?)")
    
    # Build indexer if needed
    if rebuild or 'indexer' in services:
        print("🔨 Building indexer image...")
        exit_code = run_ssh_command(
            ssh_client,
            "docker compose build indexer",
            cwd=remote_path
        )
        if exit_code != 0:
            print("❌ Failed to build indexer")
            return exit_code
    
    # Start services
    if services:
        services_str = ' '.join(services)
        print(f"🚀 Starting services: {services_str}")
        exit_code = run_ssh_command(
            ssh_client,
            f"docker compose up -d {services_str}",
            cwd=remote_path
        )
        if exit_code != 0:
            print("❌ Failed to start services")
            return exit_code
    
    # Show status
    print()
    print("📊 Service status:")
    run_ssh_command(ssh_client, "docker compose ps", cwd=remote_path)
    
    return 0


def deploy_local(
    project_path: Path,
    services: List[str],
    rebuild: bool = False
) -> int:
    """Deploy services locally."""
    print(f"📦 Deploying locally at: {project_path}")
    print()
    
    # Build indexer if needed
    if rebuild or 'indexer' in services:
        print("🔨 Building indexer image...")
        exit_code = run_local_command(
            ["docker", "compose", "build", "indexer"],
            cwd=project_path
        )
        if exit_code != 0:
            print("❌ Failed to build indexer")
            return exit_code
    
    # Start services
    if services:
        services_str = ' '.join(services)
        print(f"🚀 Starting services: {services_str}")
        exit_code = run_local_command(
            ["docker", "compose", "up", "-d"] + services,
            cwd=project_path
        )
        if exit_code != 0:
            print("❌ Failed to start services")
            return exit_code
    
    # Show status
    print()
    print("📊 Service status:")
    run_local_command(["docker", "compose", "ps"], cwd=project_path)
    
    return 0


def run_indexer_remote(
    ssh_client: SSHClient,
    remote_path: str,
    command: str = "full"
) -> int:
    """Run indexer on remote host."""
    print(f"🔍 Running indexer: {command}")
    print()
    
    exit_code = run_ssh_command(
        ssh_client,
        f"docker compose run --rm indexer python indexer.py {command}",
        cwd=remote_path
    )
    
    return exit_code


def run_indexer_local(
    project_path: Path,
    command: str = "full"
) -> int:
    """Run indexer locally."""
    print(f"🔍 Running indexer: {command}")
    print()
    
    exit_code = run_local_command(
        ["docker", "compose", "run", "--rm", "indexer", "python", "indexer.py", command],
        cwd=project_path
    )
    
    return exit_code


def main():
    parser = argparse.ArgumentParser(
        description="Deploy and manage blaze-ai-stack",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Deploy to remote host
  python deploy.py deploy --remote

  # Deploy locally
  python deploy.py deploy --local

  # Deploy specific services
  python deploy.py deploy --remote --services qdrant embeddings

  # Run indexer
  python deploy.py index --remote

  # Update and rebuild
  python deploy.py deploy --remote --rebuild
        """
    )
    
    subparsers = parser.add_subparsers(dest='command', help='Command to run')
    
    # Deploy command
    deploy_parser = subparsers.add_parser('deploy', help='Deploy services')
    deploy_parser.add_argument(
        '--remote',
        action='store_true',
        help='Deploy to remote host via SSH'
    )
    deploy_parser.add_argument(
        '--local',
        action='store_true',
        help='Deploy locally'
    )
    deploy_parser.add_argument(
        '--services',
        nargs='+',
        default=['qdrant', 'embeddings'],
        help='Services to deploy (default: qdrant embeddings)'
    )
    deploy_parser.add_argument(
        '--rebuild',
        action='store_true',
        help='Rebuild indexer image before deploying'
    )
    
    # Index command
    index_parser = subparsers.add_parser('index', help='Run indexer')
    index_parser.add_argument(
        '--remote',
        action='store_true',
        help='Run on remote host via SSH'
    )
    index_parser.add_argument(
        '--local',
        action='store_true',
        help='Run locally'
    )
    index_parser.add_argument(
        '--indexer-command',
        dest='indexer_command',
        default='full',
        help='Indexer command (default: full)'
    )
    
    args = parser.parse_args()
    
    if not args.command:
        parser.print_help()
        sys.exit(1)
    
    # Load environment variables
    project_root = Path(__file__).parent
    env_path = project_root / '.env'
    env_vars = load_env_file(env_path)
    
    # Determine if remote or local
    is_remote = args.remote or (not args.local and get_env_var(env_vars, 'DEPLOY_MODE') == 'remote')
    
    if is_remote:
        # Remote deployment
        ssh_host = get_env_var(env_vars, 'DEPLOY_HOST')
        ssh_port = int(get_env_var(env_vars, 'DEPLOY_PORT', '22'))
        ssh_user = get_env_var(env_vars, 'DEPLOY_USER')
        ssh_key = get_env_var(env_vars, 'DEPLOY_SSH_KEY')
        remote_path = get_env_var(env_vars, 'DEPLOY_REMOTE_PATH', '/opt/blaze-ai-stack')
        
        if not ssh_host or not ssh_user:
            print("❌ Missing DEPLOY_HOST or DEPLOY_USER in .env")
            print("   Required for remote deployment:")
            print("   DEPLOY_HOST=your-host")
            print("   DEPLOY_USER=your-user")
            sys.exit(1)
        
        ssh_client = connect_ssh(ssh_host, ssh_port, ssh_user, ssh_key)
        
        try:
            if args.command == 'deploy':
                exit_code = deploy_remote(
                    ssh_client,
                    remote_path,
                    args.services,
                    args.rebuild
                )
            elif args.command == 'index':
                indexer_cmd = getattr(args, 'indexer_command', 'full')
                exit_code = run_indexer_remote(
                    ssh_client,
                    remote_path,
                    indexer_cmd
                )
            else:
                print(f"Unknown command: {args.command}")
                exit_code = 1
        finally:
            ssh_client.close()
        
        sys.exit(exit_code)
    else:
        # Local deployment
        if args.command == 'deploy':
            exit_code = deploy_local(
                project_root,
                args.services,
                args.rebuild
            )
        elif args.command == 'index':
            indexer_cmd = getattr(args, 'indexer_command', 'full')
            exit_code = run_indexer_local(
                project_root,
                indexer_cmd
            )
        else:
            print(f"Unknown command: {args.command}")
            exit_code = 1
        
        sys.exit(exit_code)


if __name__ == '__main__':
    main()

