import unittest

from envguard.cli import EnvGuardError, validate_schema_structure

class TestSchemaFields(unittest.TestCase):
    def test_unknown_field_is_rejected_without_echo(self):
        marker = "requird_MARKER"
        with self.assertRaises(EnvGuardError) as caught:
            validate_schema_structure({"PORT": {marker: True}})
        self.assertNotIn(marker, str(caught.exception))
