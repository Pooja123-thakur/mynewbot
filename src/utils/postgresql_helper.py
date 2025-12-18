"""PostgreSQL helper class."""

import os

import psycopg2
from dotenv import load_dotenv

from src.utils.config_loader import get_config
from src.utils.database import IDatabase
from src.utils.log_helper import logger

load_dotenv()


class PostgreSQLHelper(IDatabase):
    """SingletonMeta controls the creation of PostgreSQL,
    ensuring that only one instance of PostgreSQL is created"""

    def __init__(self):
        logger.info("Creating PostgreSQL conn..")

        conn_str = self.__get_conn_str()
        try:
            self.connection = psycopg2.connect(**conn_str)
            self.connection.autocommit = False

            # Creating a cursor that returns rows as named tuples
            self.cursor = self.connection.cursor()
        except psycopg2.Error as err:
            logger.info("conn_str: %s ", conn_str)
            logger.error(err)
            raise

    def disconnect(self):
        """Close the connection to the database."""

        logger.info("Closing PostgreSQL conn..")
        self.connection.close()
        logger.debug("Closed PostgreSQL conn")

    def fetch_data(self, query, params):
        """
        Execute a SQL query with the given parameters and return the fetched results.

        :param query: SQL query string to be executed.
        :param params: Parameters to be used with the query.
        :return: List of tuples containing the results fetched from the database.
        :raises: psycopg2.Error if a database error occurs.
        """
        try:
            logger.debug("\nExecuting Query: %s with parameters: %s\n", query, params)
            self.cursor.execute(query, params)
            return self.cursor.fetchall()
        except psycopg2.Error as err:
            logger.exception("Database error occurred", exc_info=err)
            raise

    def execute_query(self, query, params, commit=True):
        rows_updated = 0
        try:
            logger.debug("\nExecuting Query: %s with parameters: %s\n", query, params)
            self.cursor.execute(query, params)
            rows_updated = self.cursor.rowcount
            logger.info("%d rows were updated.", rows_updated)
            if commit and rows_updated > 0:
                self.commit_transactions()
        except (psycopg2.OperationalError, psycopg2.Error) as err:
            logger.exception("Query: %s; params: %s", query, params)
            logger.exception(str(err))
        return rows_updated

    def commit_transactions(self):
        logger.debug("Committing.. !")
        self.connection.commit()

    def __get_conn_str(self):
        config = get_config("database")
        user = config["user"]
        host = config["host"]
        port = config["port"]
        database = config["database"]
        password = os.getenv("POSTGRES_PASSWORD")
        conn_str = {
            "user": user,
            "password": password,
            "host": host,
            "port": port,
            "database": database,
        }
        return conn_str

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        self.disconnect()


if __name__ == "__main__":
    with PostgreSQLHelper() as db:
        result = db.fetch_data("SELECT * FROM visa.users", ())
        print(result)
