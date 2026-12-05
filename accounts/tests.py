from unittest.mock import patch
from django.contrib.auth import get_user_model
from django.db import IntegrityError
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase
from .models import JobSeekerProfile, RecruiterProfile

User = get_user_model()

class RegistrationAPITests(APITestCase):
    def setUp(self):
        try:
            self.register_url = reverse("register")
        except Exception:
            self.register_url = "/api/auth/register/"

    def test_job_seeker_registration_creates_user_and_profile(self):
        payload = {"email": "newseeker@example.com","password": "StrongPassword123!","role": "JOB_SEEKER",}
        response = self.client.post(self.register_url, payload, format="json")

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        user = User.objects.get(email="newseeker@example.com")
        self.assertEqual(user.role, User.Role.JOB_SEEKER)
        self.assertTrue(JobSeekerProfile.objects.filter(user=user).exists())
        self.assertFalse(RecruiterProfile.objects.filter(user=user).exists())

    def test_recruiter_registration_creates_user_and_profile(self):
        payload = {"email": "newrecruiter@example.com","password": "StrongPassword123!","role": "RECRUITER",}
        response = self.client.post(self.register_url, payload, format="json")

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        user = User.objects.get(email="newrecruiter@example.com")
        self.assertEqual(user.role, User.Role.RECRUITER)
        self.assertTrue(RecruiterProfile.objects.filter(user=user).exists())
        self.assertFalse(JobSeekerProfile.objects.filter(user=user).exists())

    def test_invalid_role_rejected_and_no_user_created(self):
        payload = {"email": "hacker@example.com","password": "StrongPassword123!","role": "ADMIN",}
        response = self.client.post(self.register_url, payload, format="json")

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("role", response.data)
        self.assertFalse(User.objects.filter(email="hacker@example.com").exists())

    def test_missing_role_rejected(self):
        payload = {"email": "norole@example.com","password": "StrongPassword123!",}
        response = self.client.post(self.register_url, payload, format="json")

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(User.objects.filter(email="norole@example.com").exists())

    def test_failed_profile_creation_rolls_back_user(self):
        payload = {"email": "rollback@example.com","password": "StrongPassword123!","role": "JOB_SEEKER",}

        with patch("accounts.serializers.JobSeekerProfile.objects.create",side_effect=IntegrityError("Simulated profile creation failure"),):
            with self.assertRaises(IntegrityError):
                self.client.post(self.register_url, payload, format="json")
        self.assertFalse(User.objects.filter(email="rollback@example.com").exists())