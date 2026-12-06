import re
from datetime import UTC, datetime, timedelta

from serveur.codes import nouveau_code
from serveur.modeles import Commande, StatutCommande

MOTIF = r'AXI-[23456789A-HJ-NP-Z]{4}-[23456789A-HJ-NP-Z]{4}-[23456789A-HJ-NP-Z]{4}'


def test_code_format_et_alphabet():
    for _ in range(200):
        assert re.fullmatch(MOTIF, nouveau_code())
    assert len({nouveau_code() for _ in range(1000)}) == 1000


def test_commande_sans_whatsapp(session_test):
    c = Commande(code=nouveau_code(), statut=StatutCommande.creee, nom_fichier='m.pdf', taille=1200,
                 expiration=datetime.now(UTC) + timedelta(days=7))
    session_test.add(c)
    session_test.flush()
    assert c.id and c.whatsapp is None and c.type_document is None and c.refus is None
