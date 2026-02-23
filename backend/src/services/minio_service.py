from typing import Literal

from minio import Minio
import yaml
from urllib3.response import HTTPResponse

from src.utils.funcs import (
    run_async,
    get_next_dat_expire_date_timedelta,
)
from src.utils.decorators import format_exceptions_to_none_result
from src.utils.decorators import urllib3_http_response_to_base64
from config import settings


client = Minio(**settings.get_object_storage_client_settings())


STATUSES_FOLDER = {
    'bucket_name': 'assets',
    'prefix': 'statuses/'
}

ACHIEVEMENTS_FOLDER = {
    'bucket_name': 'assets',
    'prefix': 'achievements/'
}

CHANGELOG_BUCKET = settings.get_changelog_bucket()

MISC_BUCKET = {
    'bucket_name': 'assets',
    'prefix': 'misc/'
}


DOWNLOADING_MODES = Literal['url', 'binary']


def get_mode_func(mode=DOWNLOADING_MODES) -> callable:
    match mode:
        case 'url':
            return client.presigned_get_object
        case 'binary':
            return client.get_object


@urllib3_http_response_to_base64
@format_exceptions_to_none_result
async def get_achievement_img(achievement: str, mode=DOWNLOADING_MODES):
    descriptions = await run_async(
        client.get_object,
        ACHIEVEMENTS_FOLDER['bucket_name'],
        ACHIEVEMENTS_FOLDER['prefix'] + 'descriptions.yml'
    )
    descriptions = yaml.load(descriptions.read(), yaml.SafeLoader)
    img = await run_async(
        get_mode_func(mode),
        ACHIEVEMENTS_FOLDER['bucket_name'],
        ACHIEVEMENTS_FOLDER['prefix'] + achievement + '.png',
        get_next_dat_expire_date_timedelta()
    )
    return {
        'description': descriptions[achievement],
        'img': img
    }


@urllib3_http_response_to_base64
@format_exceptions_to_none_result
async def get_status_img(status: str, mode=DOWNLOADING_MODES):
    descriptions = await run_async(
        client.get_object,
        STATUSES_FOLDER['bucket_name'],
        STATUSES_FOLDER['prefix'] + 'descriptions.yml'
    )
    descriptions = yaml.load(descriptions.read(), yaml.SafeLoader)
    img = await run_async(
        get_mode_func(mode),
        STATUSES_FOLDER['bucket_name'],
        STATUSES_FOLDER['prefix'] + status + '.png',
        get_next_dat_expire_date_timedelta()
    )

    return {
        'description': descriptions[status],
        'img': img
    }


@urllib3_http_response_to_base64
@format_exceptions_to_none_result
async def get_photo(
        organization_id: int | str,
        email: str,
        size: int,
        mode=DOWNLOADING_MODES
) -> str | None:
    photo_url = await run_async(
        get_mode_func(mode),
            'photo',
            f'{organization_id}/{size}px/' + email + '.jpg',
            get_next_dat_expire_date_timedelta()
    )
    return photo_url


@format_exceptions_to_none_result
async def get_changelog_list():
    return await run_async(
        client.list_objects,
        CHANGELOG_BUCKET
    )


async def get_changelog(filename: str):
    return await run_async(
        client.get_object,
        CHANGELOG_BUCKET,
        filename,
    )


async def get_misc_image(filename: str) -> HTTPResponse:
    return await run_async(
        client.get_object,
        MISC_BUCKET['bucket_name'],
        MISC_BUCKET['prefix'] + filename
    )