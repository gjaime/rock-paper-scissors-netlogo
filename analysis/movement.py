"""Movement metadata shared by runners and readers; old exports imply random walks."""
import math


def movement_settings(record=None):
    record = record or {}
    mode = record.get('movement_mode', 'random')
    radius = float(record.get('vision_radius_patches', 20))
    strength = float(record.get('attraction_strength', 2))
    if mode not in ('random', 'hunt-prey'):
        raise ValueError('Unknown movement mode.')
    if not math.isfinite(radius) or radius < 0:
        raise ValueError('Vision radius must be finite and nonnegative; zero means global.')
    if not math.isfinite(strength) or not 0 <= strength <= 5:
        raise ValueError('Attraction strength must be finite and between zero and five.')
    return {'movement_mode': mode, 'vision_radius_patches': radius, 'attraction_strength': strength}


def movement_signature(record):
    settings = movement_settings(record)
    if settings['movement_mode'] == 'random' or settings['attraction_strength'] == 0:
        return ('random',)
    return ('hunt-prey', settings['vision_radius_patches'], settings['attraction_strength'])


def movement_from_args(args):
    return movement_settings({'movement_mode': getattr(args, 'movement_mode', 'random'),
        'vision_radius_patches': getattr(args, 'vision_radius', 20),
        'attraction_strength': getattr(args, 'attraction_strength', 2)})


def add_movement_arguments(parser):
    parser.add_argument('--movement-mode', choices=['random', 'hunt-prey'], default='random')
    parser.add_argument('--vision-radius', type=float, default=20, help='Prey detection radius in patches; 0 means global')
    parser.add_argument('--attraction-strength', type=float, default=2, help='Distance bias in [0, 5]; 0 reproduces the random walk')
