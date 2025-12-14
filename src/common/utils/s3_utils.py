from dataclasses import dataclass
import pathlib
import sys
from datetime import timedelta

from minio import Minio
from minio.error import MinioException, S3Error
from ..config import settings


@dataclass
class MinioUtils:
    # device_name: str = settings.remote_disk
    bucket_name = settings.bucket_name
    print(f"Current bucket is {bucket_name}")

    @staticmethod
    def __get_local_s3_client() -> Minio:
        access_key = settings.s3_access_key
        secret_key = settings.s3_secret_key
        host = settings.s3_host
        port = settings.s3_port

        client = Minio(
            f"{host}:{port}", access_key=access_key, secret_key=secret_key, secure=False
        )
        return client

    client = __get_local_s3_client()

    def fget_local_s3_object(self, objectname, filepath, bucketname=None, ):
        if not bucketname:
            bucketname = self.bucket_name
        try:
            self.client.fget_object(bucketname, objectname, filepath)
        except MinioException as err:
            print(err)
            raise err

    def fput_local_s3_object(self, object_name, filepath, bucket_name=None,):
        if not bucket_name:
            bucket_name = self.bucket_name
        try:
            self.client.fput_object(bucket_name, object_name, filepath)
        except MinioException as err:
            print(err)
            raise err

    def find_local_s3_file_by_recur(self, filename):
        buckets = self.client.list_buckets()

        for b in buckets:
            objects = self.client.list_objects(b.name, recursive=True)
            for obj in objects:
                # print(f"Current bucket: {b.name} -> {obj.object_name}")
                if filename in obj.object_name:
                    print(f"bucket: {b.name} -> {obj.object_name}")
                    return

    def find_local_s3_file(self, obj, bucket_name=None,):
        if not bucket_name:
            bucket_name = self.bucket_name
        try:
            info = self.client.stat_object(bucket_name, obj)
            print("File exist --->", info.object_name)
            return True
        except S3Error as e:
            print("Not exists:", e)
            return False

    @staticmethod
    def check_dir(file_path):
        path = pathlib.Path(file_path)
        path = pathlib.Path("/tmp") / path.relative_to("/")
        print(path)
        if not path.parent.exists():
            print(f"Dir {path} not exists")
            path.parent.mkdir(parents=True, exist_ok=True)
        return path

    def create_bucket(self, bucket_name):
        if not self.client.bucket_exists(bucket_name):
            print(f"Bucket {bucket_name} not exists")
            try:
                self.client.make_bucket(bucket_name)
            except S3Error as e:
                print(f"Error: {e}")
                raise e

    def get_s3_http_url(self, obj_path, bucket_name=None, ):
        if not bucket_name:
            bucket_name = self.bucket_name
        try:
            url = self.client.presigned_get_object(
                bucket_name, obj_path, expires=timedelta(hours=1)
            )
        except S3Error as e:
            print(f"Error: {e}")
            raise e
        return url

