import pathlib
import unittest


ROOT = pathlib.Path(__file__).resolve().parents[1]
AUTOCOACH = (ROOT / 'AutoCoach.ps1').read_text(encoding='utf-8')


class Round2PromptContractTests(unittest.TestCase):
    def test_invade_advice_never_claims_unobserved_camp_state(self):
        self.assertIn('=== ENEMY JUNGLE INVADE DECISION RULES ===', AUTOCOACH)
        self.assertIn('UP/DEAD(respawn seconds)', AUTOCOACH)
        self.assertIn('This feed does not report camp-clear events or camp availability.', AUTOCOACH)
        self.assertIn('Never claim a named camp is confirmed up.', AUTOCOACH)
        self.assertIn('the camp is visibly alive', AUTOCOACH)

    def test_player_ultimate_requires_observed_readiness(self):
        self.assertIn('=== PLAYER ABILITY READINESS LIMITATION ===', AUTOCOACH)
        self.assertIn('Ability rank/name only proves that an ability is learned', AUTOCOACH)
        self.assertIn('avoid immediate R-cast instructions', AUTOCOACH)
        self.assertIn('does not authorize enemy cooldown tracking', AUTOCOACH)

    def test_historical_record_is_snapshot_based_not_prompt_based(self):
        self.assertIn('function Get-DecisionSnapshot', AUTOCOACH)
        self.assertIn('function Normalize-DecisionRecord', AUTOCOACH)
        self.assertIn('===DECISION===', AUTOCOACH)
        self.assertIn('no_live_champion_coordinates', AUTOCOACH)
        self.assertIn('no_jungle_camp_availability', AUTOCOACH)
        self.assertIn('no_ability_cooldowns', AUTOCOACH)
        self.assertIn('Do not output private chain-of-thought', AUTOCOACH)


if __name__ == '__main__':
    unittest.main()
