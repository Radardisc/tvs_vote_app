"""
Keycloak Group Sync Scheduler

Background scheduler that monitors config files and syncs groups to Keycloak
when configuration changes are detected.

This runs as an integrated background task within the FastAPI application,
similar to tvs_scheduler.py.
"""

import asyncio
import logging
import os
from pathlib import Path
from typing import Optional

from src.keycloak_group_sync import ConfigGroupSyncManager
from src.kc_admin import KeycloakAdminClient

logger = logging.getLogger(__name__)


class KeycloakSyncConfig:
    """Configuration for Keycloak group sync scheduler"""

    def __init__(self):
        """Load configuration from environment variables."""
        self.enabled = os.getenv('KEYCLOAK_SYNC_ENABLED', 'false').lower() == 'true'
        self.sync_interval = int(os.getenv('KEYCLOAK_SYNC_INTERVAL_SECONDS', '300'))  # Default: 5 minutes
        self.config_dir = Path(os.getenv('CONFIG_DIR', 'config'))

    def __repr__(self):
        return (
            f"KeycloakSyncConfig("
            f"enabled={self.enabled}, "
            f"sync_interval={self.sync_interval}s, "
            f"config_dir={self.config_dir})"
        )


class KeycloakSyncScheduler:
    """
    Background scheduler for Keycloak group synchronization.

    Monitors config files and syncs groups to Keycloak when changes are detected.
    Runs in a continuous loop with configurable interval.
    """

    def __init__(self, config: KeycloakSyncConfig, admin_client: KeycloakAdminClient):
        """
        Initialize the scheduler.

        Args:
            config: Scheduler configuration
            admin_client: Keycloak admin client for group management
        """
        self.config = config
        self.admin_client = admin_client
        self.running = False
        self.sync_manager: Optional[ConfigGroupSyncManager] = None

    def _initialize_sync_manager(self):
        """Initialize the sync manager with config directory."""
        if not self.sync_manager:
            self.sync_manager = ConfigGroupSyncManager(
                config_dir=self.config.config_dir,
                admin_client=self.admin_client
            )
            logger.info(f"Initialized sync manager for config directory: {self.config.config_dir}")

    async def sync_groups_task(self):
        """
        Main sync task - checks for file changes and syncs groups if needed.

        On first run, syncs all groups.
        On subsequent runs, only syncs if config files have changed.
        """
        try:
            self._initialize_sync_manager()

            # Check for changes and sync if needed
            result = self.sync_manager.sync_if_changed()

            if result:
                files_processed = result.get('files_processed', 0)
                groups_found = result.get('groups_found', 0)
                sync_results = result.get('sync_results', {})

                created = len(sync_results.get('created', []))
                failed = len(sync_results.get('failed', []))

                logger.info(
                    f"Sync completed: {files_processed} files, "
                    f"{groups_found} groups, "
                    f"{created} synced, "
                    f"{failed} failed"
                )

                if failed > 0:
                    logger.error(f"Failed groups: {sync_results.get('failed', [])}")
            else:
                logger.debug("No config changes detected, skipped sync")

        except Exception as e:
            logger.error(f"Error in sync_groups_task: {e}", exc_info=True)

    async def run(self):
        """
        Main scheduler loop.

        Runs continuously, executing sync task at configured interval.
        """
        self.running = True

        logger.info("=" * 60)
        logger.info("Keycloak Group Sync Scheduler started")
        logger.info("=" * 60)
        logger.info(f"Config: {self.config}")
        logger.info(f"Monitoring config directory: {self.config.config_dir}")
        logger.info("")

        while self.running:
            try:
                await self.sync_groups_task()

            except Exception as e:
                logger.error(f"Unexpected error in scheduler loop: {e}", exc_info=True)

            # Sleep until next cycle
            await asyncio.sleep(self.config.sync_interval)

    async def start(self):
        """Start the scheduler in the background."""
        if not self.config.enabled:
            logger.info("Keycloak group sync scheduler is disabled (KEYCLOAK_SYNC_ENABLED=false)")
            return

        logger.info("Starting Keycloak group sync scheduler...")
        asyncio.create_task(self.run())

    async def stop(self):
        """Stop the scheduler gracefully."""
        if self.running:
            logger.info("Stopping Keycloak group sync scheduler...")
            self.running = False


# Singleton instance for the scheduler
_scheduler_instance: Optional[KeycloakSyncScheduler] = None


def get_keycloak_sync_scheduler(
    config: Optional[KeycloakSyncConfig] = None,
    admin_client: Optional[KeycloakAdminClient] = None
) -> Optional[KeycloakSyncScheduler]:
    """
    Get or create the singleton Keycloak sync scheduler instance.

    Args:
        config: Scheduler configuration (required on first call)
        admin_client: Keycloak admin client (required on first call)

    Returns:
        Scheduler instance or None if disabled
    """
    global _scheduler_instance

    if _scheduler_instance is None:
        if config is None:
            config = KeycloakSyncConfig()

        if not config.enabled:
            logger.info("Keycloak sync scheduler disabled")
            return None

        if admin_client is None:
            logger.warning("Cannot initialize Keycloak sync scheduler: admin_client not provided")
            return None

        _scheduler_instance = KeycloakSyncScheduler(config, admin_client)

    return _scheduler_instance


async def start_keycloak_sync_scheduler(env_file: Optional[str] = None):
    """
    Initialize and start the Keycloak group sync scheduler.

    This should be called from the FastAPI startup event.

    Args:
        env_file: Optional path to environment file for KeycloakAdminClient
    """
    config = KeycloakSyncConfig()

    if not config.enabled:
        logger.info("Keycloak group sync scheduler is disabled")
        return

    try:
        # Initialize Keycloak admin client
        if env_file:
            admin_client = KeycloakAdminClient.from_env(env_file)
        else:
            # Use environment variables directly
            admin_client = KeycloakAdminClient.from_env()

        # Get scheduler instance
        scheduler = get_keycloak_sync_scheduler(config, admin_client)

        if scheduler:
            await scheduler.start()
            logger.info("Keycloak group sync scheduler started successfully")

    except Exception as e:
        logger.error(f"Failed to start Keycloak sync scheduler: {e}", exc_info=True)
        logger.error("Continuing without Keycloak group sync")


async def stop_keycloak_sync_scheduler():
    """
    Stop the Keycloak group sync scheduler.

    This should be called from the FastAPI shutdown event.
    """
    global _scheduler_instance

    if _scheduler_instance:
        await _scheduler_instance.stop()
        _scheduler_instance = None


# Standalone script support
if __name__ == '__main__':
    """
    Run the scheduler as a standalone process.

    Usage:
        python -m src.keycloak_sync_scheduler
    """
    import sys
    from dotenv import load_dotenv

    # Load environment
    env_file = os.getenv('ENV_FILE', '.env.local')
    env_path = Path(__file__).parent.parent / env_file

    if env_path.exists():
        load_dotenv(env_path)
        logger.info(f"Loaded environment from {env_path}")
    else:
        logger.warning(f"Environment file not found: {env_path}")

    # Configure logging
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )

    # Start scheduler
    async def main():
        await start_keycloak_sync_scheduler(str(env_path) if env_path.exists() else None)

        # Keep running until interrupted
        try:
            while True:
                await asyncio.sleep(1)
        except KeyboardInterrupt:
            logger.info("Received shutdown signal")
            await stop_keycloak_sync_scheduler()

    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logger.info("Scheduler stopped")
        sys.exit(0)
