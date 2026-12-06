from datetime import UTC, datetime, timedelta

from serveur.file_taches import ajouter_tache, echouer_tache, prendre_tache, terminer_tache
from serveur.modeles import EtatTache


def test_prendre_la_plus_ancienne_et_la_marquer(session_test):
    a = ajouter_tache(session_test, 'nettoyer')
    ajouter_tache(session_test, 'nettoyer')
    session_test.commit()
    t = prendre_tache(session_test)
    assert t.id == a.id and t.etat == EtatTache.en_cours and t.essais == 1
    assert t.prise_le is not None


def test_deux_travailleurs_ne_prennent_jamais_la_meme(fabrique_test):
    with fabrique_test() as s:
        ajouter_tache(s, 'nettoyer')
        s.commit()
    s1, s2 = fabrique_test(), fabrique_test()
    try:
        t1 = prendre_tache(s1)          # transaction de s1 encore ouverte
        t2 = prendre_tache(s2)
        assert t1 is not None and t2 is None
    finally:
        s1.rollback(); s2.rollback(); s1.close(); s2.close()


def test_echec_retente_puis_abandonne(session_test):
    ajouter_tache(session_test, 'nettoyer')
    session_test.commit()
    for essai in range(1, 4):
        t = prendre_tache(session_test)
        assert t.essais == essai
        echouer_tache(session_test, t, f'panne {essai}')
        t.executer_apres = datetime.now(UTC) - timedelta(seconds=1)  # ne pas attendre dans le test
        session_test.commit()
    assert t.etat == EtatTache.echec and t.erreur == 'panne 3'
    assert prendre_tache(session_test) is None


def test_echec_repousse_la_tache(session_test):
    ajouter_tache(session_test, 'nettoyer')
    session_test.commit()
    t = prendre_tache(session_test)
    echouer_tache(session_test, t, 'panne')
    session_test.commit()
    assert t.etat == EtatTache.attente and t.executer_apres > datetime.now(UTC)


def test_tache_future_pas_encore_prise(session_test):
    ajouter_tache(session_test, 'nettoyer', executer_apres=datetime.now(UTC) + timedelta(hours=1))
    session_test.commit()
    assert prendre_tache(session_test) is None


def test_terminer(session_test):
    ajouter_tache(session_test, 'nettoyer', donnees={'a': 1})
    session_test.commit()
    t = prendre_tache(session_test)
    terminer_tache(session_test, t)
    session_test.commit()
    assert t.etat == EtatTache.faite and t.donnees == {'a': 1}
