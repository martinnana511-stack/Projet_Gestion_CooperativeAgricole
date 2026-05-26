from decimal import Decimal

def formater_montant(montant):
    """
    Formate un montant en FCFA avec séparateur de milliers.
    Exemple : 90000 -> "90 000 FCFA"
    """
    if montant is None:
        return "0 FCFA"
    try:
        valeur = float(montant)
        return f"{valeur:,.0f} FCFA".replace(",", " ")
    except (ValueError, TypeError):
        return f"{montant} FCFA"


def formater_date(date_obj):
    """
    Formate une date en français.
    Exemple : 2026-05-20 -> "20/05/2026"
    """
    if not date_obj:
        return "-"
    return date_obj.strftime("%d/%m/%Y")


def formater_pourcentage(valeur):
    """
    Formate un taux en pourcentage.
    Exemple : 10 -> "10.00%"
    """
    if valeur is None:
        return "0%"
    return f"{valeur}%"