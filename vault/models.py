from django.db import models
from django.contrib.auth.models import User


class Vault(models.Model):
    owner = models.OneToOneField(User, on_delete=models.CASCADE)
    payload = models.BinaryField()
    revision = models.PositiveIntegerField(default=0)
    recovery = models.CharField(max_length=64)


class Window(models.Model):
    bucket = models.CharField(max_length=100, primary_key=True)
    start = models.IntegerField()
    count = models.PositiveIntegerField(default=0)


class Event(models.Model):
    owner = models.ForeignKey(User, on_delete=models.CASCADE)
    action = models.CharField(max_length=50)
    at = models.DateTimeField(auto_now_add=True)
