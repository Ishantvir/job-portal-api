import os
from rest_framework import serializers
from .models import Resume

class ResumeSerializer(serializers.ModelSerializer):
    class Meta:
        model = Resume
        fields = ['id', 'file','created_at', 'updated_at']
        read_only_fields = ['id', 'created_at', 'updated_at']

    def validate_file(self, value):
        # File extension check (PDF Only)
        ext = os.path.splitext(value.name)[1].lower()
        if ext != ".pdf":
            raise serializers.ValidationError('Only PDF files (.pdf) are allowed.')

        # Max Size Check (5 MB)
        max_size = 5*1024*1024
        if value.size > max_size:
            raise serializers.ValidationError('Resume File size cannot exceed 5 MB.')
        
        header = value.read(5)
        value.seek(0)
        if header != b"%PDF-":
            raise serializers.ValidationError("Invalid PDF file content. File does not have a valid PDF signature.")

        return value


    