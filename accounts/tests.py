from unittest.mock import patch
from django.contrib.auth import get_user_model
from django.db import IntegrityError
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase
from .models import JobSeekerProfile, RecruiterProfile
from rest_framework_simplejwt.tokens import RefreshToken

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

class AuthTokenLifecycleTests(APITestCase):
    def setUp(self):
        self.login_url = "/api/auth/login/"
        self.refresh_url = "/api/auth/token/refresh/"
        self.logout_url = "/api/auth/logout/"
        self.profile_url = "/api/auth/profile/"

        self.user = User.objects.create_user(email="authuser@example.com",password="StrongPassword123!",role=User.Role.JOB_SEEKER,)

    def test_login_returns_access_and_refresh_tokens(self):
        response = self.client.post(self.login_url, {"email": "authuser@example.com", "password": "StrongPassword123!"}, format="json",)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn("access", response.data)
        self.assertIn("refresh", response.data)

    def test_refresh_token_issues_new_access_token(self):
        login_resp = self.client.post(self.login_url, {"email": "authuser@example.com", "password": "StrongPassword123!"},format="json",)
        refresh_token = login_resp.data["refresh"]

        refresh_resp = self.client.post(self.refresh_url, {"refresh": refresh_token}, format="json")
        self.assertEqual(refresh_resp.status_code, status.HTTP_200_OK)
        self.assertIn("access", refresh_resp.data)

        # Verify the newly issued access token works on a protected endpoint
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {refresh_resp.data['access']}")
        profile_resp = self.client.get(self.profile_url)
        self.assertEqual(profile_resp.status_code, status.HTTP_200_OK)

    def test_logout_blacklists_refresh_token_and_prevents_reuse(self):
        login_resp = self.client.post(self.login_url, {"email": "authuser@example.com", "password": "StrongPassword123!"}, format="json",)
        access_token = login_resp.data["access"]
        refresh_token = login_resp.data["refresh"]

        # Logout with valid access + refresh tokens
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {access_token}")
        logout_resp = self.client.post(self.logout_url, {"refresh": refresh_token}, format="json")
        self.assertEqual(logout_resp.status_code, status.HTTP_200_OK)

        # Attempt to use the blacklisted refresh token to get a new access token
        self.client.credentials()
        reuse_resp = self.client.post(self.refresh_url, {"refresh": refresh_token}, format="json")
        self.assertEqual(reuse_resp.status_code, status.HTTP_401_UNAUTHORIZED)

        # Attempt to logout again with the already-blacklisted token
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {access_token}")
        second_logout_resp = self.client.post(self.logout_url, {"refresh": refresh_token}, format="json")
        self.assertEqual(second_logout_resp.status_code, status.HTTP_400_BAD_REQUEST)

    def test_logout_with_invalid_token_returns_400(self):
        self.client.force_authenticate(user=self.user)
        response = self.client.post(self.logout_url, {"refresh": "not-a-valid-jwt-token"}, format="json")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("refresh", response.data)

    def test_unauthenticated_logout_returns_401(self):
        refresh = str(RefreshToken.for_user(self.user))
        response = self.client.post(self.logout_url, {"refresh": refresh}, format="json")
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)