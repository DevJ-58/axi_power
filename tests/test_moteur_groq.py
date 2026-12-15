"""Client Groq : on simule le réseau avec httpx.MockTransport (aucun appel réel)."""
import json
from types import SimpleNamespace

import httpx
import pytest

from moteur.groq import ADRESSE, Groq
from moteur.ia import IAIndisponible, QuotaAtteint, creer_fournisseur

SCHEMA = {'type': 'object', 'properties': {'mot': {'type': 'string'}}, 'required': ['mot']}


def client(reponse):
    vus = []

    def gerer(requete):
        vus.append(requete)
        return reponse(requete) if callable(reponse) else reponse
    return httpx.Client(transport=httpx.MockTransport(gerer)), vus


def test_appel_envoie_consigne_document_et_schema():
    c, vus = client(httpx.Response(200, json={
        'choices': [{'message': {'content': '{"mot": "bonjour"}'}}],
        'usage': {'prompt_tokens': 12, 'completion_tokens': 5}}))
    texte, usage = Groq('cle-factice', 'openai/gpt-oss-120b', client=c).appeler('Consigne', 'Document', SCHEMA)
    assert texte == '{"mot": "bonjour"}'
    assert usage == {'lus': 12, 'produits': 5}
    r = vus[0]
    assert str(r.url) == ADRESSE
    assert r.headers['authorization'] == 'Bearer cle-factice'
    corps = json.loads(r.content)
    assert corps['model'] == 'openai/gpt-oss-120b'
    assert corps['messages'] == [{'role': 'system', 'content': 'Consigne'}, {'role': 'user', 'content': 'Document'}]
    assert corps['response_format'] == {'type': 'json_schema',
                                        'json_schema': {'name': 'reponse', 'strict': False, 'schema': SCHEMA}}


def test_429_quota():
    c, _ = client(httpx.Response(429, json={'error': {'message': 'Texte fictif'}}))
    with pytest.raises(QuotaAtteint):
        Groq('k', 'm', client=c).appeler('a', 'b', SCHEMA)


@pytest.mark.parametrize('code', [401, 413, 500, 503])
def test_autres_erreurs_indisponible_sans_texte(code):
    c, _ = client(httpx.Response(code, json={'error': {'message': 'Document secret'}}))
    with pytest.raises(IAIndisponible) as e:
        Groq('k', 'm', client=c).appeler('a', 'Document secret', SCHEMA)
    assert str(code) in str(e.value) and 'secret' not in str(e.value)


def test_json_non_conforme_renvoie_vide_pour_redemander():
    # en mode non strict, Groq répond 400 avec ce message (doc Structured Outputs) : demander() redemandera
    c, _ = client(httpx.Response(400, json={'error': {'message':
        'Generated JSON does not match the expected schema. Please adjust your prompt.'}}))
    assert Groq('k', 'm', client=c).appeler('a', 'b', SCHEMA) == ('', {'lus': 0, 'produits': 0})


def test_reseau_coupe():
    def couper(requete):
        raise httpx.ConnectError('Texte fictif')
    c, _ = client(couper)
    with pytest.raises(IAIndisponible):
        Groq('k', 'm', client=c).appeler('a', 'b', SCHEMA)


def test_creer_fournisseur_groq():
    r = SimpleNamespace(ia_fournisseur='groq', groq_api_key=' gsk_x ', groq_modele='openai/gpt-oss-120b',
                        gemini_api_key='', ia_modele='m')
    ia = creer_fournisseur(r)
    assert isinstance(ia, Groq) and ia.modele == 'openai/gpt-oss-120b'
    with pytest.raises(ValueError, match='GROQ_API_KEY'):
        creer_fournisseur(SimpleNamespace(**{**vars(r), 'groq_api_key': ' '}))


def test_429_dit_combien_attendre():
    c, _ = client(httpx.Response(429, headers={'retry-after': '7.5'}, json={'error': {'message': 'x'}}))
    with pytest.raises(QuotaAtteint) as e:
        Groq('k', 'm', client=c).appeler('a', 'b', SCHEMA)
    assert e.value.attente_s == 7.5


def test_429_sans_delai_attend_une_minute():
    c, _ = client(httpx.Response(429, json={'error': {'message': 'x'}}))
    with pytest.raises(QuotaAtteint) as e:
        Groq('k', 'm', client=c).appeler('a', 'b', SCHEMA)
    assert e.value.attente_s == 60
