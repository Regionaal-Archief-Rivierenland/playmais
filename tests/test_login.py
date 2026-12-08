import pytest
import playmais

def test_incorrect_password():
    with pytest.raises(RuntimeError):
        with playmais.Playmais() as pm:
            pm.login(gebruikersnaam="Incorrect", wachtwoord="Incorrect")
        
    
