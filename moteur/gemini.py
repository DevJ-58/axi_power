"""Client Gemini : le seul fichier qui importe google-genai.

Appels et noms vérifiés dans le code du paquet installé (google-genai 3.7.0) : genai.Client(api_key=…, http_options=…),
client.models.generate_content(model=…, contents=…, config=types.GenerateContentConfig(…)),
errors.APIError (attribut code), usage_metadata (prompt_token_count, candidates_token_count,
thoughts_token_count), types.HttpOptions(timeout en ms, retry_options), types.HttpRetryOptions.
Sans retry_options, le SDK ne retente rien : on lui demande 4 essais sur les erreurs passagères,
et un délai maximum de 2 minutes par appel pour qu'un appel bloqué ne fige pas le travailleur.
Les messages d'erreur ne reprennent que le code : jamais le texte envoyé.
"""
from moteur.ia import IAIndisponible, QuotaAtteint

DELAI_MS = 120_000
ESSAIS_RESEAU = 4
CODES_PASSAGERS = (408, 429, 500, 502, 503, 504)


class Gemini:
    def __init__(self, cle: str, modele: str, client=None):
        if client is None:
            from google import genai
            from google.genai import types
            client = genai.Client(api_key=cle, http_options=types.HttpOptions(
                timeout=DELAI_MS, retry_options=types.HttpRetryOptions(
                    attempts=ESSAIS_RESEAU, http_status_codes=list(CODES_PASSAGERS))))
        self.client, self.modele = client, modele

    def appeler(self, instruction: str, contenu: str, schema: dict) -> tuple[str, dict]:
        from google.genai import errors, types

        config = types.GenerateContentConfig(system_instruction=instruction,
                                             response_mime_type='application/json',
                                             response_json_schema=schema)
        try:
            reponse = self.client.models.generate_content(model=self.modele, contents=contenu, config=config)
        except errors.APIError as e:
            if e.code == 429:
                raise QuotaAtteint('Gemini : quota atteint (429).') from None
            raise IAIndisponible(f'Gemini : erreur {e.code}.') from None
        except Exception as e:  # réseau coupé, délai dépassé…
            raise IAIndisponible(f'Gemini injoignable ({type(e).__name__}).') from None
        usage = getattr(reponse, 'usage_metadata', None)
        lus = getattr(usage, 'prompt_token_count', None) or 0
        produits = (getattr(usage, 'candidates_token_count', None) or 0) + \
            (getattr(usage, 'thoughts_token_count', None) or 0)
        return reponse.text or '', {'lus': lus, 'produits': produits}
