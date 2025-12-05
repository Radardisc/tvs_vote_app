# run_alembic.py
import sys
import os
import argparse
from dotenv import load_dotenv
from alembic.config import Config
from alembic import command

def setup_environment(env_file: str):
   if not os.path.exists(env_file):
       raise FileNotFoundError(f"Environment file not found: {env_file}")
   load_dotenv(env_file)

def main():
   parser = argparse.ArgumentParser(description='Run Alembic commands')
   parser.add_argument('--env', required=True, help='Path to .env file')
   parser.add_argument('--command', required=True, 
                      choices=['revision', 'upgrade', 'downgrade', 'current', 'history'],
                      help='Alembic command to run')
   parser.add_argument('--message', help='Migration message (for revision)')
   parser.add_argument('--revision', help='Revision identifier (for upgrade/downgrade)')
   args = parser.parse_args()

   # Add src to Python path
   sys.path.append(os.path.join(os.path.dirname(__file__), 'src'))

   # Load environment variables
   setup_environment(args.env)

   # Run alembic command
   alembic_cfg = Config("alembic.ini")
   
   if args.command == 'revision':
       if not args.message:
           raise ValueError("--message is required for revision command")
       command.revision(alembic_cfg, autogenerate=True, message=args.message)
   elif args.command == 'upgrade':
       command.upgrade(alembic_cfg, args.revision or 'head')
   elif args.command == 'downgrade':
       if not args.revision:
           raise ValueError("--revision is required for downgrade command")
       command.downgrade(alembic_cfg, args.revision)
   elif args.command == 'current':
       command.current(alembic_cfg)
   elif args.command == 'history':
       command.history(alembic_cfg)

if __name__ == "__main__":
   main()