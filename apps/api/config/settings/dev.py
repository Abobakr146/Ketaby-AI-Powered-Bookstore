import os

os.environ.setdefault(
    'DJANGO_SECRET_KEY',
    'django-insecure-ko-nxe7u4o$t%q-@w60kzw^+f#jct8jvr7q2e2j-e)t+7mc4k$',
)

from .base import *  # noqa: E402,F401,F403

DEBUG = True

ALLOWED_HOSTS = ['*']
