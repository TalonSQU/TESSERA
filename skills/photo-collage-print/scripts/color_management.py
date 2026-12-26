"""Explicit RGB ICC conversion for the optional managed collage path."""
import hashlib
import io
from pathlib import Path

MAX_PROFILE_BYTES = 4 * 1024 * 1024


def rgb_profile(raw):
    from PIL import ImageCms
    if not isinstance(raw, bytes) or not 0 < len(raw) <= MAX_PROFILE_BYTES:
        raise ValueError('ICC_SIZE')
    try:
        profile = ImageCms.ImageCmsProfile(io.BytesIO(raw))
        if profile.profile.xcolor_space.strip() != 'RGB':
            raise ValueError('ICC_NOT_RGB')
        return profile
    except (OSError, TypeError, ImageCms.PyCMSError) as exc:
        raise ValueError('ICC_INVALID') from exc


def load_config(config, base):
    if (not isinstance(config, dict) or set(config) != {'target_icc', 'assume_srgb'} or
            not isinstance(config['target_icc'], str) or not config['target_icc'] or
            type(config['assume_srgb']) is not bool):
        raise ValueError('ICC_OPTIONS')
    path = Path(base) / config['target_icc']
    if path.is_symlink() or not path.is_file():
        raise ValueError('ICC_FILE')
    with path.open('rb') as stream:
        raw = stream.read(MAX_PROFILE_BYTES + 1)
    if not raw or len(raw) > MAX_PROFILE_BYTES:
        raise ValueError('ICC_SIZE')
    return {'path': path, 'raw': raw, 'profile': rgb_profile(raw),
            'assume_srgb': config['assume_srgb'],
            'record': {'target_sha256': hashlib.sha256(raw).hexdigest(),
                       'assume_srgb': config['assume_srgb'], 'intent': 'RELATIVE_COLORIMETRIC'}}


def convert(image, target):
    from PIL import ImageCms
    if image.mode != 'RGB':
        raise ValueError('ICC_SOURCE_MODE')
    raw = image.info.get('icc_profile')
    if 'icc_profile' in image.info:
        source = rgb_profile(raw)
    elif target['assume_srgb']:
        source = ImageCms.createProfile('sRGB')
    else:
        raise ValueError('ICC_SOURCE_UNTAGGED')
    try:
        return ImageCms.profileToProfile(image, source, target['profile'], outputMode='RGB',
                                         renderingIntent=ImageCms.Intent.RELATIVE_COLORIMETRIC)
    except (OSError, ValueError, ImageCms.PyCMSError) as exc:
        raise ValueError('ICC_TRANSFORM') from exc


def solid(size, color, target):
    """Interpret user-facing color literals as sRGB before targeting the profile."""
    from PIL import Image
    with Image.new('RGB', (1, 1), color) as sample:
        with convert(sample, {**target, 'assume_srgb': True}) as transformed:
            pixel = transformed.getpixel((0, 0))
    return Image.new('RGB', size, pixel)
