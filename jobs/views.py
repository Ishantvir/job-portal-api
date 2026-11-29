from rest_framework import viewsets
from rest_framework.exceptions import PermissionDenied
from django.db.models import Q

from .models import Job
from .serializers import JobSerializer
from .permissions import IsRecruiterAndOwnerOrReadOnly

class JobViewSet(viewsets.ModelViewSet):
    serializer_class = JobSerializer
    permission_classes = [IsRecruiterAndOwnerOrReadOnly]

    filterset_fields = ['location','job_type','company','experience_required',]
    search_fields = ['title','description','company__name','location',]
    ordering_fields = ['created_at','salary_min','salary_max','experience_required',]
    ordering = ['-created_at']

    def get_queryset(self):
        user = self.request.user
        base_qs = (Job.objects.select_related("company").prefetch_related("skills"))

        if (user.is_authenticated and getattr(user, "role", None) == "RECRUITER"):
            recruiter_profile = getattr(user, "recruiter_profile", None)
            if recruiter_profile:
                return base_qs.filter(Q(is_active=True) | Q(company__recruiter=recruiter_profile))
        return base_qs.filter(is_active=True)

    def perform_update(self, serializer):
        new_company = serializer.validated_data.get("company")
        recruiter_profile = getattr(self.request.user, "recruiter_profile", None)

        if new_company and (recruiter_profile is None or new_company.recruiter_id != recruiter_profile.id):
            raise PermissionDenied("You cannot assign this job to a company you do not own.")
        serializer.save()
