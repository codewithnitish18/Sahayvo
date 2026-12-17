import os

from django.conf import settings
from django.core.files.storage import FileSystemStorage
from django.utils.deconstruct import deconstructible


@deconstructible
class PrivateMediaStorage(FileSystemStorage):
    """
    File storage rooted strictly in PRIVATE_MEDIA_ROOT (media/private/).
    base_url=None guarantees Django never generates a public URL for private files.
    """

    def __init__(self):
        super().__init__(base_url=None)

    @property
    def base_url(self):
        return None

    @property
    def base_location(self) -> str:
        return str(settings.PRIVATE_MEDIA_ROOT)

    @property
    def location(self) -> str:
        return os.path.abspath(self.base_location)

    def url(self, name: str | None) -> str:
        raise ValueError("Private verification documents do not have a public URL.")


private_media_storage = PrivateMediaStorage()
