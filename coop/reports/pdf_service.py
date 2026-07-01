"""
Service de génération de PDF à partir de templates HTML.
On utilise xhtml2pdf pour la conversion.
"""
from io import BytesIO
from django.template.loader import get_template
from django.http import HttpResponse
from xhtml2pdf import pisa


def generer_pdf(template_path, context, filename="document.pdf"):
    """
    Géneration d'un PDF à partir d'un template HTML.
    
    Args:
        template_path (str): Chemin du template (ex: 'coop/pdf/facture_vente.html')
        context (dict): Contexte à passer au template
        filename (str): Nom du fichier PDF à télécharger
    
    Returns:
        HttpResponse: Réponse HTTP avec le PDF en inline
    """
    template = get_template(template_path)
    html = template.render(context)
    
    result = BytesIO()
    pdf = pisa.pisaDocument(BytesIO(html.encode("UTF-8")), result)
    
    if pdf.err:
        return HttpResponse("Erreur lors de la génération du PDF", status=500)
    
    response = HttpResponse(result.getvalue(), content_type='application/pdf')
    response['Content-Disposition'] = f'inline; filename="{filename}"'
    return response