import re
from django.core.exceptions import ValidationError
from decimal import Decimal, InvalidOperation

def valider_telephone(telephone):
    """
    Valide un numéro de téléphone burkinabè.
    Formats acceptés : 70123456 ou +22670123456
    """
    if not telephone:
        raise ValidationError("Le numéro de téléphone ne peut pas être vide.")
        
    telephone = str(telephone).strip().replace(" ", "")
    pattern = r'^(\+226)?[0-9]{8}$'
    if not re.match(pattern, telephone):
        raise ValidationError(
            f"Numéro de téléphone invalide : '{telephone}'. "
            "Format attendu : 70123456 ou +22670123456"
        )
    return telephone


def valider_quantite(quantite):
    """Vérifie que la quantité est strictement positive."""
    try:
        valeur = Decimal(str(quantite))
    except (ValueError, InvalidOperation):
        raise ValidationError("La quantité doit être un nombre valide.")
        
    if valeur <= 0:
        raise ValidationError("La quantité doit être strictement supérieure à zéro.")
    return valeur


def valider_montant(montant):
    """Vérifie que le montant est strictement positif."""
    try:
        valeur = Decimal(str(montant))
    except (ValueError, InvalidOperation):
        raise ValidationError("Le montant doit être un nombre valide.")
        
    if valeur <= 0:
        raise ValidationError("Le montant doit être strictement supérieur à zéro.")
    return valeur