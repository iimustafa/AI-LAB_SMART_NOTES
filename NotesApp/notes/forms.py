from django import forms

from .models import Note


class NoteForm(forms.ModelForm):
    class Meta:
        model = Note
        fields = ["title", "body"]
        widgets = {
            "title": forms.TextInput(attrs={"dir": "auto", "autocomplete": "off"}),
            "body": forms.Textarea(attrs={"dir": "auto"}),
        }


class QuestionForm(forms.Form):
    question = forms.CharField(
        max_length=500,
        widget=forms.TextInput(
            attrs={"dir": "auto", "autocomplete": "off", "placeholder": "Type your question"}
        ),
    )


class IdeaMixForm(forms.Form):
    first = forms.ModelChoiceField(Note.objects.order_by("title"), label="First note")
    second = forms.ModelChoiceField(Note.objects.order_by("title"), label="Second note")

    def clean(self):
        data = super().clean()
        if data.get("first") and data.get("first") == data.get("second"):
            raise forms.ValidationError("Choose two different notes.")
        return data
