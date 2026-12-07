"""Refus d'un fichier, avec le message à montrer à l'étudiant."""

MESSAGES = {
    'type': "Ce fichier n'est ni un Word (.docx) ni un PDF. Envoie ton document dans l'un de ces deux formats.",
    'ancien_word': "Ce fichier est à l'ancien format Word (.doc). Ouvre-le dans Word et enregistre-le en .docx.",
    'taille': "Ton fichier fait {mo} Mo : la limite est de 25 Mo. Compresse les images dans Word "
              "(Fichier, Compresser les images) ou enregistre un PDF plus léger.",
    'pages': "Ton document fait {n} pages : la limite est de 200 pages. Envoie la partie à présenter, sans les annexes.",
    'scanne': "Ce PDF est une suite de photos de pages : on ne peut pas lire son texte sans l'inventer. "
              "Envoie le fichier Word d'origine, ou un PDF enregistré depuis Word.",
    'protege': "Ce PDF est protégé par un mot de passe. Enregistre-le sans protection, puis renvoie-le.",
    'macros': "Ce fichier Word contient des macros. Enregistre-le en « Document Word (.docx) », sans macros.",
    'illisible': "On n'arrive pas à ouvrir ce fichier : il est peut-être abîmé. "
                 "Ouvre-le sur ton ordinateur, enregistre-le de nouveau et renvoie-le.",
    'analyse': "On n'a pas réussi à analyser ton document. Écris-nous sur WhatsApp avec ton code de suivi : "
               "tu n'as rien payé.",
    'trop_pauvre': "Ton document n'a pas assez de contenu pour une soutenance. Complète-le et renvoie-le : "
                   "tu n'as rien payé.",
    'sans_titres': "On n'a trouvé aucun titre dans ton document : on ne peut pas le découper en parties. "
                   "Mets les titres de tes parties en gras, ou avec le style « Titre 1 » de Word, puis renvoie-le : "
                   "tu n'as rien payé.",
    'abandon': 'Tu as choisi de renvoyer un document complété. Recommence en envoyant ton document.',
}


class FichierRefuse(Exception):
    def __init__(self, raison: str, **valeurs):
        self.raison = raison
        self.message = MESSAGES[raison].format(**valeurs)
        super().__init__(self.message)
