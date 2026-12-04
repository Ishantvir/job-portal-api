import os
import shutil
import tempfile
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings
from rest_framework import status
from rest_framework.test import APITestCase
from accounts.models import JobSeekerProfile, RecruiterProfile
from .models import Resume

User = get_user_model()
TEMP_MEDIA_ROOT = tempfile.mkdtemp()

@override_settings(MEDIA_ROOT=TEMP_MEDIA_ROOT)
class ResumeAPITests(APITestCase):
    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(TEMP_MEDIA_ROOT, ignore_errors=True)

    def setUp(self):
        # Job Seeker A
        self.seeker_a = User.objects.create_user(email="seekera@example.com",password="Password123!",role=User.Role.JOB_SEEKER,)
        self.seeker_a_profile, _ = JobSeekerProfile.objects.get_or_create(user=self.seeker_a)

        # Job Seeker B
        self.seeker_b = User.objects.create_user(email="seekerb@example.com",password="Password123!",role=User.Role.JOB_SEEKER,)
        self.seeker_b_profile, _ = JobSeekerProfile.objects.get_or_create(user=self.seeker_b)

        # Recruiter
        self.recruiter = User.objects.create_user(email="recruiter@example.com",password="Password123!",role=User.Role.RECRUITER,)
        RecruiterProfile.objects.get_or_create(user=self.recruiter)

        self.url = "/api/resumes/"

    def make_valid_pdf(self, filename="resume.pdf", content=b"%PDF-1.4\nValid test resume content"):
        return SimpleUploadedFile(filename, content, content_type="application/pdf")

    # Valid PDF upload
    def test_01_valid_pdf_upload(self):
        self.client.force_authenticate(user=self.seeker_a)
        response = self.client.post(self.url, {"file": self.make_valid_pdf()}, format="multipart")
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertTrue(Resume.objects.filter(job_seeker=self.seeker_a_profile).exists())

    # Invalid file extension
    def test_02_invalid_file_extension(self):
        self.client.force_authenticate(user=self.seeker_a)
        bad_ext_file = SimpleUploadedFile("resume.docx", b"%PDF-1.4 fake docx", content_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document")
        response = self.client.post(self.url, {"file": bad_ext_file}, format="multipart")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("file", response.data)

    # Non-PDF content with .pdf extension 
    def test_03_fake_pdf_content_rejected(self):
        self.client.force_authenticate(user=self.seeker_a)
        fake_pdf = SimpleUploadedFile("malicious.pdf", b"MZ\x90\x00NotARealPDFFile", content_type="application/pdf")
        response = self.client.post(self.url, {"file": fake_pdf}, format="multipart")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("file", response.data)

    # File larger than 5 MB 
    def test_04_file_larger_than_5mb_rejected(self):
        self.client.force_authenticate(user=self.seeker_a)
        oversized_content = b"%PDF-1.4\n" + (b"0" * (5 * 1024 * 1024 + 10))
        large_pdf = SimpleUploadedFile("huge_resume.pdf", oversized_content, content_type="application/pdf")
        response = self.client.post(self.url, {"file": large_pdf}, format="multipart")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("file", response.data)

    # Replace with valid PDF
    def test_05_replace_with_valid_pdf(self):
        self.client.force_authenticate(user=self.seeker_a)

        # Initial upload
        self.client.post(self.url, {"file": self.make_valid_pdf("first.pdf")}, format="multipart")
        resume = Resume.objects.get(job_seeker=self.seeker_a_profile)
        old_path = resume.file.path
        self.assertTrue(os.path.exists(old_path))

        # Replacement upload
        replace_response = self.client.post(self.url, {"file": self.make_valid_pdf("second.pdf")}, format="multipart")
        self.assertEqual(replace_response.status_code, status.HTTP_200_OK)

        resume.refresh_from_db()
        new_path = resume.file.path
        self.assertNotEqual(old_path, new_path)
        self.assertTrue(os.path.exists(new_path))
        self.assertFalse(os.path.exists(old_path))

    # Replace with invalid PDF
    def test_06_replace_with_invalid_pdf_preserves_old_resume(self):
        self.client.force_authenticate(user=self.seeker_a)

        # Initial valid upload
        self.client.post(self.url, {"file": self.make_valid_pdf("original.pdf")}, format="multipart")
        resume = Resume.objects.get(job_seeker=self.seeker_a_profile)
        original_path = resume.file.path
        original_name = resume.file.name

        # Attempt invalid replacement
        invalid_replacement = SimpleUploadedFile("corrupt.pdf", b"NotAPDFHeader", content_type="application/pdf")
        response = self.client.post(self.url, {"file": invalid_replacement}, format="multipart")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

        # Verify DB record and physical file are intact
        resume.refresh_from_db()
        self.assertEqual(resume.file.name, original_name)
        self.assertTrue(os.path.exists(original_path))

    # Job seeker retrieves own resume 
    def test_07_job_seeker_retrieves_own_resume_isolated_from_others(self):
        self.client.force_authenticate(user=self.seeker_a)
        self.client.post(self.url, {"file": self.make_valid_pdf("seeker_a.pdf")}, format="multipart")

        # Seeker A gets own resume 
        response_a = self.client.get(self.url)
        self.assertEqual(response_a.status_code, status.HTTP_200_OK)
        self.assertIn("seeker_a", response_a.data["file"])

        # Seeker B calling GET /api/resumes/ only checks Seeker B's profile
        self.client.force_authenticate(user=self.seeker_b)
        response_b = self.client.get(self.url)
        self.assertEqual(response_b.status_code, status.HTTP_404_NOT_FOUND)

    # Recruiter accesses resume 
    def test_08_recruiter_cannot_access_resume_endpoint(self):
        self.client.force_authenticate(user=self.recruiter)
        get_resp = self.client.get(self.url)
        post_resp = self.client.post(self.url, {"file": self.make_valid_pdf()}, format="multipart")
        del_resp = self.client.delete(self.url)

        self.assertEqual(get_resp.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(post_resp.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(del_resp.status_code, status.HTTP_403_FORBIDDEN)

    # Anonymous user uploads resume 
    def test_09_anonymous_user_cannot_upload_resume(self):
        response = self.client.post(self.url, {"file": self.make_valid_pdf()}, format="multipart")
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    # Job seeker deletes own resume 
    def test_10_and_12_job_seeker_deletes_own_resume_and_file_removed(self):
        self.client.force_authenticate(user=self.seeker_a)
        self.client.post(self.url, {"file": self.make_valid_pdf("to_delete.pdf")}, format="multipart")
        resume = Resume.objects.get(job_seeker=self.seeker_a_profile)
        file_path = resume.file.path
        self.assertTrue(os.path.exists(file_path))

        delete_response = self.client.delete(self.url)
        self.assertEqual(delete_response.status_code, status.HTTP_204_NO_CONTENT)
        self.assertFalse(Resume.objects.filter(job_seeker=self.seeker_a_profile).exists())
        self.assertFalse(os.path.exists(file_path))

    # Delete when no resume exists -> 404 Not Found
    def test_11_delete_when_no_resume_exists_returns_404(self):
        self.client.force_authenticate(user=self.seeker_a)
        response = self.client.delete(self.url)
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)