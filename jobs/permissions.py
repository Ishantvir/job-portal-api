from rest_framework.permissions import BasePermission, SAFE_METHODS
from companies.models import Company

class IsRecruiterAndOwnerOrReadOnly(BasePermission):
    def has_permission(self, request, view):
        if request.method in SAFE_METHODS:
            return True
        if not request.user or not request.user.is_authenticated:
            return False
        if getattr(request.user, "role", None) != "RECRUITER":
            return False
        
        recruiter_profile = getattr(request.user, "recruiter_profile", None)
        
        if recruiter_profile is None:
            return False
        if request.method == "POST":
            company_id = request.data.get("company")
            if not company_id:
                return False
            return Company.objects.filter(id=company_id,recruiter=recruiter_profile).exists()
        return True
    

    def has_object_permission(self, request, view, obj):
        if request.method in SAFE_METHODS:
            return True
        recruiter_profile = getattr(request.user, "recruiter_profile", None)
        return (recruiter_profile is not None and obj.company.recruiter_id == recruiter_profile.id)