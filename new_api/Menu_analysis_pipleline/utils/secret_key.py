import os
import json 
import botocore
import botocore.session
from aws_secretsmanager_caching import SecretCache, SecretCacheConfig
from configs.config import Settings

settings= Settings()

class AwsSecretManager:
    def __init__(self):
        self.session = botocore.session.get_session()
        self.SECRET_NAME = settings.SECRET_NAME
        self.AWS_REGION_NAME = settings.AWS_REGION_NAME
        self.client = self.session.create_client(
            service_name="secretsmanager", region_name=self.AWS_REGION_NAME
        )

    def get_secrets(self)->bool:
        try:
            cache_config = SecretCacheConfig()
            cache = SecretCache(config=cache_config, client=self.client)
            secret = cache.get_secret_string(self.SECRET_NAME)
            secret = json.loads(secret)
            if secret:
                for key, val in secret.items():
                    os.environ[key] = val
        except Exception as e:
            return False
        return True