from uuid import uuid4
from django.utils import timezone

def generer_numero_facture(prefixe='FAC'):
    """
    Génère un numéro de facture unique basé sur la date du jour et un token unique.
    Exemple : VTE-20260520-A3F9B2
    """
    date_str = timezone.now().strftime('%Y%m%d')
    code = uuid4().hex[:6].upper()
    return f"{prefixe}-{date_str}-{code}"