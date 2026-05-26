# accounts/admin.py
from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from django.contrib.auth.models import User
from .models import Profil


class ProfilInline(admin.StackedInline):
    model = Profil
    can_delete = False
    extra = 0
    fields = ['role', 'telephone']  # ← Plus de est_producteur ici


class UserAdmin(BaseUserAdmin):
    inlines = [ProfilInline]
    
    list_display = (
        'username',
        'email',
        'first_name',
        'last_name',
        'get_type_utilisateur',
        'get_role',
        'is_staff',
    )
    
    list_filter = BaseUserAdmin.list_filter + ('profil__role',)
    
    def get_type_utilisateur(self, obj):
        if hasattr(obj, 'membre'):
            return "🌾 Agriculteur"
        elif hasattr(obj, 'profil'):
            return "👔 Personnel"
        return "🔧 Admin Technique"
    get_type_utilisateur.short_description = "Type"
    
    def get_role(self, obj):
        if hasattr(obj, 'profil') and obj.profil.role:
            return obj.profil.get_role_display()
        return "-"  # ← Plus de gestion est_producteur
    get_role.short_description = "Rôle"


admin.site.unregister(User)
admin.site.register(User, UserAdmin)