from datetime import timedelta
from django.contrib.auth import get_user_model
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APITestCase
from accounts.models import JobSeekerProfile, RecruiterProfile
from companies.models import Company
from skills.models import Skill
from .models import Job 

User = get_user_model()

class JobAPITests(APITestCase):
    def setUp(self):
        # Create Recruiter A
        self.recruiter_a_user = User.objects.create_user(email="recruitera@example.com",password="Password123!",role=User.Role.RECRUITER)
        self.recruiter_a_profile = RecruiterProfile.objects.create(user=self.recruiter_a_user,phone="1111111111",designation="Tech Lead")

        # Create Recruiter B
        self.recruiter_b_user = User.objects.create_user(email="recruiterb@example.com",password="Password123!",role=User.Role.RECRUITER)
        self.recruiter_b_profile = RecruiterProfile.objects.create(user=self.recruiter_b_user,phone="2222222222",designation="HR Manager")

        # Create Job Seeker
        self.seeker_user = User.objects.create_user(email="seekera@example.com",password="Password123!", role=User.Role.JOB_SEEKER)

        self.seeker_profile, _ = JobSeekerProfile.objects.get_or_create(user=self.seeker_user,defaults={"phone": "3333333333","location": "Delhi"})

        # Create Companies
        self.company_a = Company.objects.create(recruiter=self.recruiter_a_profile,name="TechCorp India",location="Delhi")
        self.company_b = Company.objects.create(recruiter=self.recruiter_b_profile,name="Cloud Systems",location="Bangalore")

        # Create Skills
        self.skill_python = Skill.objects.create(name="Python")
        self.skill_react = Skill.objects.create(name="React")

        # Create Active Jobs
        self.job_1 = Job.objects.create(company=self.company_a,title="Senior Python Backend Developer",description="Build REST APIs using Django.",location="Delhi",job_type=Job.JobType.FULL_TIME,salary_min=80000,salary_max=120000,experience_required=3,is_active=True)
        self.job_1.skills.add(self.skill_python)

        self.job_2 = Job.objects.create(company=self.company_b,title="Frontend React Intern",description="Build UI components.",location="Bangalore",job_type=Job.JobType.INTERNSHIP,salary_min=20000,salary_max=30000,experience_required=0,is_active=True)
        self.job_2.skills.add(self.skill_react)

        # Make job_1 older than job_2
        Job.objects.filter(id=self.job_1.id).update(created_at=timezone.now() - timedelta(days=2))
        self.job_1.refresh_from_db()

        # Create Inactive Job
        self.inactive_job = Job.objects.create(company=self.company_a,title="Closed Legacy Developer",description="No longer accepting applications.",location="Delhi",job_type=Job.JobType.FULL_TIME,salary_min=50000,salary_max=70000,experience_required=2,is_active=False)

        self.list_url = "/api/jobs/"

    def detail_url(self, job_id):
        return f"/api/jobs/{job_id}/"

    def get_results(self, response):
        if isinstance(response.data, dict) and "results" in response.data:
            return response.data["results"]
        return response.data

    # PUBLIC BROWSING, FILTERING & ORDERING
    def test_1_public_users_can_view_active_jobs(self):
        response = self.client.get(self.list_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)

        results = self.get_results(response)
        returned_ids = [job["id"] for job in results]

        self.assertCountEqual(returned_ids,[self.job_1.id, self.job_2.id])

    def test_2_inactive_jobs_are_not_exposed_publicly(self):
            #2. Inactive jobs are excluded from public list and detail endpoints.
            # List check
            list_response = self.client.get(self.list_url)
            results = self.get_results(list_response)
            returned_ids = [job["id"] for job in results]
            self.assertNotIn(self.inactive_job.id, returned_ids)

            # Detail check
            detail_response = self.client.get(self.detail_url(self.inactive_job.id))
            self.assertEqual(detail_response.status_code, status.HTTP_404_NOT_FOUND)

    def test_3_search_returns_matching_jobs(self):
        #3. Search query (?search=Python) returns matching jobs.
        response = self.client.get(self.list_url, {"search": "Python"})
        self.assertEqual(response.status_code, status.HTTP_200_OK)

        results = self.get_results(response)
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]["id"], self.job_1.id)

    def test_4_location_filtering_works(self):
        #4. Location filtering (?location=Delhi) returns only matching locations.
        response = self.client.get(self.list_url, {"location": "Delhi"})
        self.assertEqual(response.status_code, status.HTTP_200_OK)

        results = self.get_results(response)
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]["id"], self.job_1.id)

    def test_5_job_type_filtering_works(self):
        #5. Job type filtering (?job_type=INTERNSHIP) returns matching job types.
        response = self.client.get(self.list_url, {"job_type": "INTERNSHIP"})
        self.assertEqual(response.status_code, status.HTTP_200_OK)

        results = self.get_results(response)
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]["id"], self.job_2.id)

    def test_6_company_filtering_works(self):
        #6 Company filtering (?company=<id>) returns jobs for that company.
        response = self.client.get(self.list_url, {"company": self.company_b.id})
        self.assertEqual(response.status_code, status.HTTP_200_OK)

        results = self.get_results(response)
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]["id"], self.job_2.id)

    def test_7_ordering_works(self):
        #7 Ordering (?ordering=-created_at and ?ordering=salary_min) works properly.
        # Newest first (job_2 was created after job_1)
        newest_response = self.client.get(self.list_url, {"ordering": "-created_at"})
        self.assertEqual(newest_response.status_code, status.HTTP_200_OK)
        newest_results = self.get_results(newest_response)
        self.assertEqual(newest_results[0]["id"], self.job_2.id)
        self.assertEqual(newest_results[1]["id"], self.job_1.id)

        # Highest minimum salary first
        salary_response = self.client.get(self.list_url, {"ordering": "-salary_min"})
        self.assertEqual(salary_response.status_code, status.HTTP_200_OK)
        salary_results = self.get_results(salary_response)
        self.assertEqual(salary_results[0]["id"], self.job_1.id)
        self.assertEqual(salary_results[1]["id"], self.job_2.id)


    # ROLE & OWNERSHIP PERMISSIONS
    def test_8_job_seekers_cannot_create_jobs(self):
        #8 Job seekers attempting to POST a job -> 403 Forbidden.
        self.client.force_authenticate(user=self.seeker_user)
        payload = {"company": self.company_a.id,"title": "Unauthorized Job","description": "Job seekers cannot post jobs.",}
        response = self.client.post(self.list_url, payload, format="json")
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_9_recruiters_can_create_jobs_for_own_companies(self):
        #9Recruiters can POST jobs for companies they own -> 201 Created.
        self.client.force_authenticate(user=self.recruiter_a_user)
        payload = {"company": self.company_a.id,"title": "Django Tech Lead","description": "Lead backend engineering.","location": "Delhi","job_type": Job.JobType.FULL_TIME,"salary_min": 100000,"salary_max": 150000,"experience_required": 5,"skills": [self.skill_python.id],}
        response = self.client.post(self.list_url, payload, format="json")
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data["title"], "Django Tech Lead")

    def test_10_recruiters_cannot_modify_another_recruiters_jobs(self):
        #10 Recruiter A cannot PATCH or DELETE Recruiter B's job -> 403 Forbidden.
        self.client.force_authenticate(user=self.recruiter_a_user)

        # Attempt PATCH
        patch_response = self.client.patch(self.detail_url(self.job_2.id),{"title": "Hijacked Job Title"},format="json",)
        self.assertEqual(patch_response.status_code, status.HTTP_403_FORBIDDEN)

        # Attempt DELETE
        delete_response = self.client.delete(self.detail_url(self.job_2.id))
        self.assertEqual(delete_response.status_code,status.HTTP_403_FORBIDDEN)

    def test_public_user_can_view_active_job_detail(self):
        response = self.client.get(self.detail_url(self.job_1.id))
        self.assertEqual(response.status_code,status.HTTP_200_OK)