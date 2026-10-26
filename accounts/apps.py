from django.apps import AppConfig


class AccountsConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'accounts'

    # Register account signal handlers when Django loads this app.
    # Inputs: self: AccountsConfig; requires Django app initialization and accounts.signals.
    # Output: Returns None; importing accounts.signals connects the User post-save receiver.
    def ready(self):
        import accounts.signals
    
