from django import forms
from django.core.exceptions import ValidationError

from .models import Village


class VillageNameForm(forms.ModelForm):
    """
    Simple form to update the name of a Village.
    """

    class Meta:
        model = Village
        fields = ["name"]
        widgets = {
            "name": forms.TextInput(
                attrs={"placeholder": "Enter village name", "class": "form-control"},
            ),
        }
        help_texts = {
            "name": "A short, unique name for the village.",
        }

    def clean_name(self):
        name = (self.cleaned_data.get("name") or "").strip()
        if not name:
            raise ValidationError("Name cannot be blank.")
        return name
