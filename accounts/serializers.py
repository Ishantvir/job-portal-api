from django.contrib.auth import get_user_model
from django.db import transaction
from rest_framework import serializers
from .models import User, JobSeekerProfile, RecruiterProfile
from skills.models import Skill
from skills.serializers import SkillSerializer

User = get_user_model()

class userSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, min_length=8, style={"input_type":"password"})
    role = serializers.ChoiceField(choices=User.Role.choices, required = True)

    class Meta:
        model = User
        fields = ['id','email', 'password', 'role']
        read_only_fields = ['id']
        # extra_kwargs = {
        #     'password': {
        #         'write_only': True, 
        #         'style': {'input_type': 'password'}
        #     }
        # }
    
    def validate_role(self, value):
        if value not in [User.Role.JOB_SEEKER, User.Role.RECRUITER]:
            raise serializers.ValidationError("Invalid role. Must be either JOB_SEEKER or RECRUITER.")
        return value 

    def create(self, validated_data):
        role = validated_data["role"]

        with transaction.atomic():
            user = User.objects.create_user(email=validated_data["email"], password=validated_data["password"], role=role,)

            if role == User.Role.JOB_SEEKER:
                JobSeekerProfile.objects.create(user=user)
            elif role == User.Role.RECRUITER:
                RecruiterProfile.objects.create(user=user)
            else:
                raise serializers.ValidationError({"role":"Unsupported user role."})
            
        # password = validated_data.pop('password')
        # user = User(**validated_data)
        # user.set_password(password)
        # user.save()

        return user

class JobSeekerProfileSerializer(serializers.ModelSerializer):
    skills_details = SkillSerializer(source="skills", many=True, read_only=True)
    skills = serializers.PrimaryKeyRelatedField(queryset=Skill.objects.all(), many=True, write_only=True, required=False)
    
    class Meta:
        model = JobSeekerProfile
        fields = ['id','phone','location', 'skills_details','skills','bio']

class RecruiterProfileSerializer(serializers.ModelSerializer):
    class Meta:
        model = RecruiterProfile
        fields = ['id','phone','designation']