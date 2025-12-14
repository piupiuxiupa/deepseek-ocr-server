import platform
from functools import lru_cache
from pathlib import Path
from typing import Optional

# from dotenv import load_dotenv
from pydantic_settings import BaseSettings, SettingsConfigDict


def get_env_file():
    env_file = Path(__file__).parent / ".env"
    if platform.system() == "Windows":
        env_file = Path(__file__).parent / ".prod_env"
    print(env_file)

    return env_file


@lru_cache
class Settings(BaseSettings):
    # Database config info
    mysql_db_host: Optional[str] = None
    mysql_db_username: Optional[str] = None
    mysql_db_passwd: Optional[str] = None
    mysql_db_port: Optional[str] = None

    doris_db_host: Optional[str] = None
    doris_db_username: Optional[str] = None
    doris_db_passwd: Optional[str] = None
    doris_db_port: Optional[str] = None

    ## Loguru config
    log_level: Optional[str] = "INFO"

    server_name: Optional[str] = None
    title: Optional[str] = None
    description: Optional[str] = None
    tags: Optional[str] = None

    model_path: Optional[str] = None

    s3_access_key: Optional[str] = None
    s3_secret_key: Optional[str] = None
    s3_host: Optional[str] = None
    s3_port: Optional[str] = None
    
    bucket_name: Optional[str] = None
    
    model_config = SettingsConfigDict(
        env_file=get_env_file(), env_file_encoding="utf-8"
    )


# load_dotenv(dotenv_path=get_env_file())

settings = Settings()
