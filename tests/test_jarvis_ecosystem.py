import unittest
from unittest.mock import patch
import world_calendar, creative_studio, companion

class HolidayTests(unittest.TestCase):
 def test_country_code_validation(self):
  with self.assertRaises(ValueError): world_calendar.public_holidays("USA",2026)
 def test_holiday_format(self):
  value=world_calendar.describe_holidays([{"date":"2026-01-01","localName":"New Year","countryCode":"US","types":["Public"],"subdivisionCodes":["US-TX"]}])
  self.assertIn("New Year",value); self.assertIn("US-TX",value)
 def test_empty_holidays(self):
  self.assertEqual(world_calendar.describe_holidays([]),"No matching holidays were returned.")
 def test_v4_holiday_types_are_formatted(self):
  value=world_calendar.describe_holidays([{"date":"2026-12-25","name":"Christmas Day","countryCode":"US","holidayTypes":"Public"}])
  self.assertIn("Christmas Day",value); self.assertIn("Public",value)
 def test_worldwide_uses_supported_v3_aggregation(self):
  with patch.object(world_calendar,"_get",return_value=[]) as get:
   world_calendar.worldwide_upcoming()
  get.assert_called_once_with("/NextPublicHolidaysWorldwide",base_url=world_calendar.WORLDWIDE_V3_BASE_URL)

class CreativeStudioTests(unittest.TestCase):
 def test_discovery(self):
  with patch("creative_studio.shutil.which",return_value=None): found=creative_studio.discover_tools()
  self.assertIn("blender",[x["id"] for x in found]); self.assertTrue(all(not x["installed"] for x in found))
 def test_launch_requires_approval(self):
  self.assertFalse(creative_studio.launch_tool("blender")["launched"])
 def test_workflow_guides(self):
  self.assertIn("Blender",creative_studio.workflow_guide("sculpt and animate a character"))
  self.assertIn("FreeCAD",creative_studio.workflow_guide("parametric mechanical part"))

class CompanionTests(unittest.TestCase):
 def test_joke_and_encouragement(self):
  self.assertIsInstance(companion.tell_joke(),str); self.assertIsInstance(companion.cheer_up(),str)

if __name__=="__main__": unittest.main()
