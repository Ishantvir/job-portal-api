from rest_framework import status
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.response import Response
from rest_framework.views import APIView
from accounts.permissions import IsJobSeeker
from .models import Resume
from .serializers import ResumeSerializer

class ResumeView(APIView):
    permission_classes = [IsJobSeeker]
    parser_classes = [MultiPartParser, FormParser]

    def get(self, request):
        profile = getattr(request.user, 'job_seeker_profile', None)
        if not profile:
            return Response({"error":"Job Seeker profile not found."}, status=status.HTTP_404_NOT_FOUND,)
        
        resume = getattr(profile, "resume", None)
        if not resume:
            return Response({"error":"No resume found."}, status=status.HTTP_404_NOT_FOUND,)

        serializer = ResumeSerializer(resume)
        return Response(serializer.data, status=status.HTTP_200_OK)

    def post(self, request):
        profile = getattr(request.user, "job_seeker_profile", None)
        if not profile:
            return Response({'error':"Job Seeker profile not found"}, status=status.HTTP_404_NOT_FOUND,)

        existing_resume = getattr(profile, 'resume', None)
        old_file = existing_resume.file if existing_resume else None
        old_file_name = old_file.name if old_file else None

        if existing_resume:
            serializer = ResumeSerializer(existing_resume, data=request.data)
            status_code = status.HTTP_200_OK
        else:
            serializer = ResumeSerializer(data=request.data)
            status_code = status.HTTP_201_CREATED

        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

        updated_resume = serializer.save(job_seeker=profile)

        if old_file and old_file_name != updated_resume.file.name:
            old_file.storage.delete(old_file_name)

        return Response(serializer.data, status=status_code)

    def delete(self, request):
        profile = getattr(request.user, "job_seeker_profile", None)
        if not profile:
            return Response({"error":"Job seeker profile not found."}, status=status.HTTP_404_NOT_FOUND)

        resume = getattr(profile, "resume", None)
        if not resume:
            return Response({"error": "No resume found to delete."}, status=status.HTTP_404_NOT_FOUND,)

        file_name = resume.file.name if resume.file else None 
        storage = resume.file.storage if resume.file else None

        resume.delete()
        if storage and file_name:
            storage.delete(file_name)

        return Response({"message":"Resume delete successfully."},status=status.HTTP_204_NO_CONTENT,)