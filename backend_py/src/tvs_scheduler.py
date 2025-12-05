"""
TVS Scheduler - Background worker for synchronizing votes with TVS cluster.

This module implements a continuous background process that:
1. Starts scheduled votes on TVS at the appropriate time
2. Polls for vote URLs from TVS once votes are started
3. Fetches results from TVS after votes end

Run as a separate process alongside the web server:
    python -m src.tvs_scheduler
"""

import asyncio
import logging
import os
import sys
from datetime import datetime
from dotenv import load_dotenv
from typing import List

# Add src to path
sys.path.insert(0, os.path.dirname(__file__))

from db.database import get_session_local
from db import queries, models
from tvs_client import get_tvs_client, TVSClient
from uuid import UUID

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class TVSSchedulerConfig:
    """Configuration for TVS scheduler"""

    def __init__(self):
        self.sync_interval = int(os.getenv('TVS_SYNC_INTERVAL_SECONDS', '30'))
        self.max_retries = int(os.getenv('TVS_RESULT_MAX_RETRIES', '10'))

    def __repr__(self):
        return f"TVSSchedulerConfig(sync_interval={self.sync_interval}s, max_retries={self.max_retries})"


class TVSScheduler:
    """Background scheduler for TVS synchronization"""

    def __init__(self, config: TVSSchedulerConfig, tvs_client: TVSClient):
        self.config = config
        self.tvs_client = tvs_client
        self.running = False

    async def task_start_scheduled_votes(self):
        """
        Task 1: Start votes that have reached their scheduled_start time.
        Query: scheduled_start <= NOW() AND tvs_sync_status = 'pending'
        """
        session = get_session_local()
        try:
            votes = await queries.get_votes_pending_start(session)

            if not votes:
                return

            logger.info(f"Found {len(votes)} votes pending start")

            for vote in votes:
                try:
                    # Calculate vote duration in seconds
                    duration_seconds = int((vote.lifecycle.scheduled_end - vote.lifecycle.scheduled_start).total_seconds())

                    # Start vote on TVS using injected client
                    auth_scheme = os.getenv('TVS_AUTH_SCHEME', 'header$X-Voter-Id')
                    result = await self.tvs_client.start_vote(
                        vote_type=vote.vote_type,
                        vote_options=vote.vote_options,
                        duration_seconds=duration_seconds,
                        auth_scheme=auth_scheme
                    )

                    tvs_uuid = UUID(result['vote_uuid'])
                    quality = result['quality']

                    logger.info(f"Started vote {vote.id} on TVS: tvs_uuid={tvs_uuid}, quality={quality}")

                    # Update database
                    await queries.update_vote_tvs_started(session, vote.id, tvs_uuid)

                except Exception as e:
                    logger.error(f"Failed to start vote {vote.id} on TVS: {e}", exc_info=True)
                    # Don't mark as failed yet - will retry on next cycle

        finally:
            session.close()

    async def task_fetch_vote_urls(self):
        """
        Task 2: Fetch vote URLs for votes that have been started.
        Query: tvs_sync_status = 'started' AND vote_urls IS NULL
        """
        session = get_session_local()
        try:
            votes = await queries.get_votes_awaiting_urls(session)

            if not votes:
                return

            logger.info(f"Found {len(votes)} votes awaiting URLs")

            for vote in votes:
                try:
                    if not vote.tvs_vote_uuid:
                        logger.warning(f"Vote {vote.id} marked as started but has no tvs_vote_uuid")
                        continue

                    # Get vote info from TVS using injected client
                    vote_info = await self.tvs_client.get_vote_info(vote.tvs_vote_uuid)

                    if not vote_info:
                        logger.debug(f"Vote info not yet available for {vote.id} (tvs_uuid={vote.tvs_vote_uuid})")
                        continue

                    # Check if vote_urls are available
                    vote_urls = vote_info.get('vote_urls')
                    if vote_urls:
                        logger.info(f"Received vote URLs for {vote.id}: {vote_urls}")

                        # Update database
                        await queries.update_vote_urls(session, vote.id, vote_urls)
                    else:
                        logger.debug(f"Vote URLs not yet available for {vote.id}")

                except Exception as e:
                    logger.error(f"Failed to fetch URLs for vote {vote.id}: {e}", exc_info=True)

        finally:
            session.close()

    async def task_fetch_results(self):
        """
        Task 3: Fetch results for votes that have ended.
        Query: scheduled_end <= NOW() AND tvs_sync_status = 'urls_received'
        """
        session = get_session_local()
        try:
            votes = await queries.get_votes_awaiting_results(session, self.config.max_retries)

            if not votes:
                return

            logger.info(f"Found {len(votes)} votes awaiting results")

            for vote in votes:
                try:
                    if not vote.tvs_vote_uuid:
                        logger.warning(f"Vote {vote.id} has no tvs_vote_uuid")
                        await queries.mark_vote_sync_failed(session, vote.id)
                        continue

                    # Get results from TVS using injected client
                    results = await self.tvs_client.get_vote_results(vote.tvs_vote_uuid)

                    if results and results.get('status') == 'Completed':
                        logger.info(f"Received results for vote {vote.id} from TVS")

                        # Update database with results
                        await queries.update_vote_tvs_results(session, vote.id, results)

                    elif results:
                        # Results exist but vote not completed yet
                        logger.info(f"Vote {vote.id} not yet completed on TVS (status={results.get('status')})")
                        await queries.increment_vote_retry_count(session, vote.id)

                    else:
                        # Results not available yet
                        logger.debug(f"Results not yet available for vote {vote.id}")
                        await queries.increment_vote_retry_count(session, vote.id)

                        # Check if max retries exceeded
                        if vote.sync_retry_count + 1 >= self.config.max_retries:
                            logger.error(f"Max retries exceeded for vote {vote.id}, marking as failed")
                            await queries.mark_vote_sync_failed(session, vote.id)

                except Exception as e:
                    logger.error(f"Failed to fetch results for vote {vote.id}: {e}", exc_info=True)
                    await queries.increment_vote_retry_count(session, vote.id)

                    # Check if max retries exceeded
                    if vote.sync_retry_count + 1 >= self.config.max_retries:
                        logger.error(f"Max retries exceeded for vote {vote.id} after error, marking as failed")
                        await queries.mark_vote_sync_failed(session, vote.id)

        finally:
            session.close()

    async def run_cycle(self):
        """Run one complete synchronization cycle"""
        logger.debug("Running TVS synchronization cycle")

        try:
            # Task 1: Start scheduled votes
            await self.task_start_scheduled_votes()

            # Task 2: Fetch vote URLs
            await self.task_fetch_vote_urls()

            # Task 3: Fetch results
            await self.task_fetch_results()

        except Exception as e:
            logger.error(f"Error in synchronization cycle: {e}", exc_info=True)

    async def run(self):
        """Main scheduler loop"""
        self.running = True
        logger.info(f"TVS Scheduler starting with config: {self.config}")
        logger.info(f"Sync interval: {self.config.sync_interval} seconds")

        while self.running:
            try:
                await self.run_cycle()
            except Exception as e:
                logger.error(f"Unexpected error in scheduler: {e}", exc_info=True)

            # Sleep until next cycle
            await asyncio.sleep(self.config.sync_interval)

    def stop(self):
        """Stop the scheduler"""
        logger.info("Stopping TVS scheduler")
        self.running = False


async def main():
    """Main entry point for the scheduler"""
    # Load environment variables
    env_file = os.getenv('ENV_FILE', '.env')
    if os.path.exists(env_file):
        load_dotenv(env_file)
        logger.info(f"Loaded environment from {env_file}")
    else:
        logger.warning(f"Environment file {env_file} not found, using system environment")

    # Create configuration
    config = TVSSchedulerConfig()

    # Create TVS client
    tvs_client = get_tvs_client()

    # Create and run scheduler
    scheduler = TVSScheduler(config, tvs_client)

    try:
        await scheduler.run()
    except KeyboardInterrupt:
        logger.info("Received keyboard interrupt")
        scheduler.stop()
    finally:
        await tvs_client.close()
        logger.info("TVS scheduler stopped")


if __name__ == "__main__":
    asyncio.run(main())
