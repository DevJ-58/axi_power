"""Client Groq : le seul fichier qui parle à Groq.

Vérifié dans la doc officielle (console.groq.com/docs) : POST https://api.groq.com/openai/v1/chat/completions,
en-tête « Authorization: Bearer <clé> », response_format de type json_schema (name, strict, schema),
texte dans choices[0].message.content, jetons dans usage.prompt_tokens et usage.completion_tokens,
429 quand une limite est atteinte. Mode non strict : nos schémas n'ont pas tous les champs obligatoires
qu'exige le mode strict ; un JSON non conforme renvoie 400 et demander() le redemande.
Les messages d'erreur ne reprennent que le code : jamais le texte envoyé.
"""
import httpx

from moteur.ia import IAIndisponible, QuotaAtteint

ADRESSE = 'https://api.groq.com/openai/v1/chat/completions'
DELAI_S = 120
ATTENTE_QUOTA_S = 60  # sans retry-after : la limite de Groq se compte par minute
ESSAIS_RESEAU = 4
CODES_PASSAGERS = (408, 500, 502, 503, 504)
SCHEMA_REFUSE = 'does not match the expected schema'


class Groq:
    def __init__(self, cle: str, modele: str, client: httpx.Client | None = None):
        self.cle, self.modele = cle, modele
        self.client = client or httpx.Client(timeout=DELAI_S)

    def _envoyer(self, corps: dict) -> httpx.Response:
        for essai in range(ESSAIS_RESEAU):
            try:
                r = self.client.post(ADRESSE, json=corps, headers={'Authorization': f'Bearer {self.cle}'})
            except httpx.HTTPError as e:  # réseau coupé, délai dépassé…
                if essai == ESSAIS_RESEAU - 1:
                    raise IAIndisponible(f'Groq injoignable ({type(e).__name__}).') from None
                continue
            if r.status_code not in CODES_PASSAGERS or essai == ESSAIS_RESEAU - 1:
                return r
        return r

    def appeler(self, instruction: str, contenu: str, schema: dict) -> tuple[str, dict]:
        r = self._envoyer({
            'model': self.modele,
            'messages': [{'role': 'system', 'content': instruction}, {'role': 'user', 'content': contenu}],
            'response_format': {'type': 'json_schema',
                                'json_schema': {'name': 'reponse', 'strict': False, 'schema': schema}},
        })
        if r.status_code == 429:  # limite par minute : Groq dit combien attendre (retry-after, en secondes)
            try:
                attente = float(r.headers.get('retry-after', ''))
            except ValueError:
                attente = ATTENTE_QUOTA_S
            raise QuotaAtteint('Groq : quota atteint (429).', attente_s=attente)
        if r.status_code == 400 and SCHEMA_REFUSE in r.text:
            return '', {'lus': 0, 'produits': 0}
        if r.status_code != 200:
            raise IAIndisponible(f'Groq : erreur {r.status_code}.')
        donnees = r.json()
        usage = donnees.get('usage') or {}
        texte = (donnees.get('choices') or [{}])[0].get('message', {}).get('content') or ''
        return texte, {'lus': usage.get('prompt_tokens') or 0, 'produits': usage.get('completion_tokens') or 0}
