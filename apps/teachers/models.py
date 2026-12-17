from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models
from django.contrib.auth import get_user_model
from apps.accounts.models import Department

User = get_user_model()

class TeacherProfile(models.Model):
    EMPLOYMENT_TYPES = (
        ('full_time', 'Full Time'),
        ('part_time', 'Part Time'),
        ('contract', 'Contract'),
    )
    
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='teacher_profile')
    teacher_id = models.CharField(max_length=20, unique=True)
    department = models.ForeignKey(Department, on_delete=models.SET_NULL, null=True)
    employment_type = models.CharField(max_length=20, choices=EMPLOYMENT_TYPES)
    qualification = models.CharField(max_length=200)
    specialization = models.CharField(max_length=200)
    joining_date = models.DateField()
    subjects_taught = models.ManyToManyField('students.Subject', related_name='teachers', blank=True)
    
    def __str__(self):
        return f"{self.teacher_id} - {self.user.get_full_name()}"

class Salary(models.Model):
    PAYMENT_STATUS = (
        ('pending', 'Pending'),
        ('paid', 'Paid'),
        ('late', 'Late'),
    )
    
    teacher = models.ForeignKey(TeacherProfile, on_delete=models.CASCADE, related_name='salaries')
    month = models.DateField()
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    bonus = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    deduction = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    net_amount = models.DecimalField(max_digits=10, decimal_places=2)
    payment_date = models.DateField(null=True, blank=True)
    payment_status = models.CharField(max_length=20, choices=PAYMENT_STATUS, default='pending')
    payment_method = models.CharField(max_length=50, blank=True)
    remarks = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    def save(self, *args, **kwargs):
        self.net_amount = self.amount + self.bonus - self.deduction
        super().save(*args, **kwargs)
    
    class Meta:
        unique_together = ['teacher', 'month']
        ordering = ['-month']
    
    def __str__(self):
        return f"{self.teacher} - {self.month.strftime('%B %Y')}"

class Assignment(models.Model):
    STATUS_CHOICES = (
        ('draft', 'Draft'),
        ('published', 'Published'),
        ('closed', 'Closed'),
    )
    
    subject = models.ForeignKey('students.Subject', on_delete=models.CASCADE, related_name='assignments')
    teacher = models.ForeignKey(TeacherProfile, on_delete=models.CASCADE)
    title = models.CharField(max_length=200)
    description = models.TextField()
    file = models.FileField(upload_to='assignments/', null=True, blank=True)
    due_date = models.DateTimeField()
    total_marks = models.IntegerField(default=100, validators=[MinValueValidator(1)])
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='draft')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    def __str__(self):
        return f"{self.subject.code} - {self.title}"

# Lowest percentage needed for each letter grade, checked from the top down.
GRADE_BANDS = (
    (90, 'A'),
    (80, 'B+'),
    (70, 'B'),
    (60, 'C+'),
    (50, 'C'),
    (40, 'D'),
)


def letter_grade_for(percentage):
    """Return the letter grade for a percentage between 0 and 100."""
    for minimum, letter in GRADE_BANDS:
        if percentage >= minimum:
            return letter
    return 'F'


class Grade(models.Model):
    student = models.ForeignKey('students.StudentProfile', on_delete=models.CASCADE, related_name='grades')
    subject = models.ForeignKey('students.Subject', on_delete=models.CASCADE)
    assignment = models.ForeignKey(Assignment, on_delete=models.CASCADE, null=True, blank=True)
    exam_type = models.CharField(max_length=50)
    marks_obtained = models.FloatField(validators=[MinValueValidator(0)])
    total_marks = models.IntegerField(validators=[MinValueValidator(1)])
    percentage = models.FloatField()
    grade_letter = models.CharField(max_length=2)
    remarks = models.TextField(blank=True)
    uploaded_by = models.ForeignKey(TeacherProfile, on_delete=models.SET_NULL, null=True)
    uploaded_at = models.DateTimeField(auto_now_add=True)

    def clean(self):
        super().clean()
        if self.total_marks is not None and self.total_marks <= 0:
            raise ValidationError({'total_marks': 'Total marks must be greater than 0.'})
        if self.marks_obtained is not None and self.total_marks:
            if self.marks_obtained < 0:
                raise ValidationError({'marks_obtained': 'Marks cannot be negative.'})
            if self.marks_obtained > self.total_marks:
                raise ValidationError({'marks_obtained': 'Marks cannot be more than the total marks.'})

    def save(self, *args, **kwargs):
        # Never store an impossible grade, even if a caller skipped form validation.
        self.clean()
        self.percentage = (self.marks_obtained / self.total_marks) * 100
        self.grade_letter = letter_grade_for(self.percentage)
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.student} - {self.subject} - {self.grade_letter}"

class Attendance(models.Model):
    student = models.ForeignKey('students.StudentProfile', on_delete=models.CASCADE, related_name='attendance')
    subject = models.ForeignKey('students.Subject', on_delete=models.CASCADE)
    date = models.DateField()
    is_present = models.BooleanField(default=False)
    marked_by = models.ForeignKey(TeacherProfile, on_delete=models.SET_NULL, null=True)
    remarks = models.TextField(blank=True)
    marked_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        unique_together = ['student', 'subject', 'date']
    
    def __str__(self):
        return f"{self.student} - {self.subject} - {self.date}"