from django import forms

from .models import Assignment


class AssignmentForm(forms.ModelForm):
    """Assignment form that only offers (and only accepts) the teacher's own subjects."""

    class Meta:
        model = Assignment
        fields = ['subject', 'title', 'description', 'file', 'due_date', 'total_marks', 'status']
        widgets = {
            'due_date': forms.DateTimeInput(attrs={'type': 'datetime-local', 'class': 'form-control'}),
            'description': forms.Textarea(attrs={'rows': 4, 'class': 'form-control'}),
            'title': forms.TextInput(attrs={'class': 'form-control'}),
            'subject': forms.Select(attrs={'class': 'form-control'}),
            'total_marks': forms.NumberInput(attrs={'class': 'form-control', 'min': 1}),
            'status': forms.Select(attrs={'class': 'form-control'}),
        }

    def __init__(self, *args, teacher, **kwargs):
        super().__init__(*args, **kwargs)
        # The same restriction applies when showing the form and when saving it,
        # so a hand-made POST cannot pick a subject the teacher does not teach.
        self.fields['subject'].queryset = teacher.subjects_taught.all()

