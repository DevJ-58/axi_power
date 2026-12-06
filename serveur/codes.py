"""Code de suivi d'une commande : AXI-XXXX-XXXX-XXXX, tiré au hasard, sans lettres ambiguës."""
import secrets

ALPHABET = '23456789ABCDEFGHJKLMNPQRSTUVWXYZ'  # 32 symboles : ni 0, ni O, ni 1, ni I


def nouveau_code() -> str:
    """12 symboles aléatoires (60 bits) : impossible à deviner en essayant."""
    groupes = (''.join(secrets.choice(ALPHABET) for _ in range(4)) for _ in range(3))
    return 'AXI-' + '-'.join(groupes)
