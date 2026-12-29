"""The evening run fails only when a person has something to do. What stays open is said either way, and the public status
stays "incomplete" as long as the coverage is."""

import contextlib
import datetime as dt
import io
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
import urllib.error
from unittest.mock import patch

import sovereign_watch as sw
import test_sovereign_intake as fixtures


class OutcomeTests(unittest.TestCase):
    def setUp(self):
        fixtures.PipelineTests.setUp(self)
        self.stack.enter_context(patch.object(sw, 'LOGS_DIR', self.root / 'logs'))
        self.stack.enter_context(patch.object(sys, 'argv', ['sovereign_watch.py', '--sweep']))
        self.stack.enter_context(patch.object(sw, 'run_rebuilds'))

    def run_command(self):
        """The command as the timer's service runs it: its exit status and its lines."""
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
            code = sw.main() or 0
        return code, out.getvalue().splitlines()

    def refuse(self, code=404):
        self.fetch.side_effect = urllib.error.HTTPError('https://example.test/feed', code, 'Not Found', {}, None)

    def last_answer(self, days, hour=12):
        store = sw.load_store()
        self.day = dt.datetime.now(dt.timezone.utc).replace(hour=hour, minute=59 if hour else 0) - dt.timedelta(days=days)
        store['source_states']['fixture']['last_success'] = self.day.isoformat()
        sw.save_store(store)
        self.spoken = f'{self.day.day} {self.day:%B %Y}'

    def evenings(self, number):
        """That many evenings in a row, each as its exit status and what it asks a person to do."""
        result = []
        for _ in range(number):
            code, lines = self.run_command()
            result.append((code, [x.removeprefix('FOR A PERSON: ') for x in lines if x.startswith('FOR A PERSON')]))
        return result

    def named(self, cause):
        record = next(iter(sw.load_store()['document_states'].values()))
        return f"Set aside unread after 3 failed passes ({cause}): {record['item']['title']}, {record['item']['url']}"

    def test_a_copy_without_the_private_packs_can_say_so(self):
        with patch.object(sw, 'sweep_local_regulations_packs', side_effect=FileNotFoundError('no packs')) as packs:
            code, lines = self.run_command()
            self.assertEqual(code, 1)
            self.assertTrue([x for x in lines if x.startswith('FOR A PERSON: The local rule packs could not')])
            packs.reset_mock()
            with patch.object(sw, 'LOCAL_PACKS', False):
                code, lines = self.run_command()
            packs.assert_not_called()
        self.assertEqual(code, 0, lines)
        self.assertIn('Known: The local rule packs are switched off and were not checked.', lines)
        self.assertEqual(sw.load_store()['last_run_status'], 'incomplete')

    def last_notice(self):
        args, kwargs = self.notify.call_args
        return args[0], args[1], kwargs.get('urgency')

    def test_a_complete_pass_ends_well(self):
        code, lines = self.run_command()
        self.assertEqual(code, 0)
        self.assertFalse([x for x in lines if x.startswith('FOR A PERSON')])
        self.assertEqual(self.last_notice()[::2], ('Sovereign Watch complete', 'normal'))

    def test_a_short_outage_is_said_and_does_not_fail(self):
        """Fails on the version before, which failed for any source on any evening."""
        self.run_command()
        self.last_answer(sw.SILENT_DAYS)
        self.refuse(503)
        code, lines = self.run_command()
        self.assertEqual(code, 0)
        self.assertIn('Known: Fixture authority gave no good answer this time (HTTPError: HTTP Error 503: Not Found); '
                      f'last good answer on {self.spoken}.', lines)
        self.assertEqual(sw.load_store()['last_run_status'], 'incomplete')  # the coverage is what it is
        title, text, urgency = self.last_notice()
        self.assertEqual((title, urgency), ('Sovereign Watch incomplete', 'normal'))
        self.assertIn('Nothing to do.', text)

    def test_a_source_silent_for_too_long_is_named_with_its_last_good_day_and_fails(self):
        self.run_command()
        self.last_answer(sw.SILENT_DAYS + 1)
        self.refuse()
        code, lines = self.run_command()
        self.assertEqual(code, 1)
        named = [x for x in lines if x.startswith('FOR A PERSON')]
        self.assertEqual(named, [f'FOR A PERSON: Fixture authority has been silent for {sw.SILENT_DAYS + 1} days, last good answer on '
                                 f'{self.spoken} (HTTPError: HTTP Error 404: Not Found).'])
        title, text, urgency = self.last_notice()
        self.assertEqual((title, urgency), ('Sovereign Watch: something to do', 'critical'))
        self.assertIn(self.spoken, text)

    def test_silence_is_counted_on_the_calendar(self):
        """The timer's start wavers by minutes, so hours would make the first failing evening a matter of chance."""
        self.run_command()
        self.refuse()
        for days, hour, expected in ((sw.SILENT_DAYS, 0, 0), (sw.SILENT_DAYS + 1, 23, 1)):
            self.last_answer(days, hour)
            with self.subTest(days=days, hour=hour):
                self.assertEqual(self.run_command()[0], expected)

    def test_a_source_that_never_answered_needs_a_person_at_once(self):
        self.refuse()
        code, lines = self.run_command()
        self.assertEqual(code, 1)
        self.assertTrue(any('has never given a good answer' in x for x in lines))

    def test_a_known_refusal_is_listed_and_does_not_fail_until_the_note_goes(self):
        self.run_command()
        self.last_answer(75)
        self.refuse()
        with patch.object(sw, 'REGULATORY_TARGETS', [dict(fixtures.TARGET, refuses_us='seen by a person')]):
            code, lines = self.run_command()
        self.assertEqual(code, 0)
        self.assertIn(f'Known: Fixture authority refuses the request, as known; last good answer on {self.spoken}.', lines)
        self.assertEqual(sw.load_store()['last_run_status'], 'incomplete')
        self.assertEqual(self.run_command()[0], 1)

    def test_a_known_refusal_hides_no_other_source(self):
        other = dict(fixtures.TARGET, id='other', name='Other authority', url='https://other.test/feed')
        with patch.object(sw, 'REGULATORY_TARGETS', [dict(fixtures.TARGET, refuses_us='seen by a person'), other]):
            self.refuse()
            code, lines = self.run_command()
        self.assertEqual(code, 1)
        self.assertEqual([x[:30] for x in lines if x.startswith('FOR A PERSON')], ['FOR A PERSON: Other authority '])

    OTHER = dict(fixtures.TARGET, id='other', name='Other authority', url='https://other.test/feed')
    CLOSED = dict(fixtures.TARGET, id='closed', name='Closed authority', url='https://closed.test/feed', refuses_us='seen by a person')

    def answers(self, **feeds):
        """Only these sources answer, each with this text; for every other one no address can be found."""
        def fetch(url, *args, **kwargs):
            for name, text in feeds.items():
                if url == f'https://{name}.test/feed':
                    return text
            raise urllib.error.URLError(OSError(-3, 'Temporary failure in name resolution'))
        self.fetch.side_effect = fetch

    def after_a_good_evening(self, targets, retired=False, **feeds):
        """The exit status and a person's lines of a run in which only these sources answer, on the day after a good one."""
        sw.STORE_FILE.unlink(missing_ok=True)
        with patch.object(sw, 'REGULATORY_TARGETS', targets):
            self.answers(example=fixtures.feed(), other=fixtures.feed(), closed=fixtures.feed())
            self.assertEqual(self.run_command()[0], 0)
            if retired:  # a source that is no longer in the list keeps its last state in the store
                store = sw.load_store()
                store['source_states']['retired'] = dict(store['source_states']['fixture'], name='Old authority', status='failed',
                                                         entries=retired)
                sw.save_store(store)
            self.answers(**feeds)
            code, lines = self.run_command()
        self.assertTrue([x for x in lines if x.startswith('Known: Fixture authority gave no good answer this time')], lines)
        return code, [x.removeprefix('FOR A PERSON: ') for x in lines if x.startswith('FOR A PERSON')]

    def test_a_pass_in_which_no_source_answers_needs_a_person(self):
        """Fails on the version before: on 27 December 2026 the computer had no network yet, no source gave an answer, and
        the run ended well."""
        for targets in ([fixtures.TARGET, self.OTHER], [fixtures.TARGET, self.OTHER, self.CLOSED]):
            for retired in (False, 3):
                with self.subTest(sources=len(targets), retired=retired):
                    self.assertEqual(self.after_a_good_evening(targets, retired), (1, [sw.NO_SOURCE_AT_ALL]))
                    self.assertEqual(self.last_notice()[::2], ('Sovereign Watch: something to do', 'critical'))

    def test_one_answer_shows_that_the_network_is_there(self):
        targets = [fixtures.TARGET, self.OTHER, self.CLOSED]
        endless = fixtures.feed(2, next_page_url='https://other.test/more')  # its second page is not to be had: limited, yet it answered
        for name, feeds in (('whole', {'other': fixtures.feed()}), ('in part', {'other': endless}), ('the one that refuses', {'closed': fixtures.feed()})):
            for retired in (False, 3):
                with self.subTest(name, retired=retired):
                    self.assertEqual(self.after_a_good_evening(targets, retired, **feeds), (0, []))

    def test_one_source_alone_cannot_tell_its_own_outage_from_a_missing_network(self):
        self.assertEqual(self.after_a_good_evening([fixtures.TARGET, self.CLOSED]), (0, []))

    def test_a_document_that_is_tried_again_does_not_fail(self):
        self.model.side_effect = sw.ModelCallError('model timeout')
        code, lines = self.run_command()
        self.assertEqual(code, 0)
        self.assertIn('Known: 1 document(s) are tried again at the next pass.', lines)
        self.assertEqual(sw.load_store()['last_run_status'], 'incomplete')

    def test_a_document_left_for_the_next_pass_is_counted_once(self):
        self.fetch.return_value = fixtures.feed(3)
        self.model.side_effect = sw.ModelCallError('model timeout')
        with patch.object(sw, 'MAX_DOCUMENT_CHECKS', 1):
            _code, lines = self.run_command()
        self.assertEqual([x for x in lines if x.startswith('Known')], ['Known: 3 document(s) are tried again at the next pass.',
                                                                       'Known: 2 document check(s) did not fit into this pass.'])

    def test_a_model_out_of_reach_fails_every_evening_until_it_answers(self):
        """The same waiting document, no new one: it stays waiting, so that every evening asks the model again."""
        for error in ('model connection failure', 'model HTTP status 404'):
            sw.save_store({})
            self.model.side_effect = sw.ModelCallError(error)
            with self.subTest(error=error):
                self.assertEqual(self.evenings(sw.CAPTURE_FAILURE_RUNS + 2),
                                 [(1, [f'The local model could not be reached ({error}).'])] * (sw.CAPTURE_FAILURE_RUNS + 2))
                self.assertEqual(sw.load_store()['last_run_status'], 'incomplete')
                self.assertNotIn('last_complete_run', sw.load_store())
                self.model.side_effect = None
                self.assertEqual(self.evenings(1), [(0, [])])
                self.assertEqual(sw.load_store()['last_run_status'], 'complete')

    def test_a_model_without_a_usable_answer_is_told_on_the_third_evening_and_at_every_new_try(self):
        for error in ('model timeout', 'model response lacks text content', 'model output token limit reached', 'model response exceeds byte limit',
                      'model response is not valid JSON', 'model response lacks a message object', 'model content is not a JSON object', None):
            sw.save_store({})
            self.model.side_effect = sw.ModelCallError(error) if error else None
            self.model.return_value = None if error is None else dict(fixtures.RESULT)
            with self.subTest(error=error):
                told = self.evenings(10)
                line = self.named(error or 'invalid model schema')
                self.assertEqual(told, [(0, [])] * 2 + [(1, [line])] + [(0, [])] * 6 + [(1, [line])])

    def test_an_answer_the_checks_refuse_and_a_text_without_keyword_are_only_counted(self):
        self.model.return_value = dict(fixtures.RESULT, evidence_quote='This quote is absent from the document.')
        self.assertEqual(self.evenings(3), [(0, [])] * 3)
        self.assertEqual(sw.load_store()['last_pass']['not_evaluated_by_reason'], {'model assessment unsuccessful': 1})
        sw.save_store({})
        text = 'Ordinary information. ' * 2000
        self.capture.return_value = text, 'a' * 64, fixtures.intake.digest(text)
        self.assertEqual(self.evenings(3), [(0, [])] * 3)
        self.assertEqual(sw.load_store()['last_pass']['not_evaluated_by_reason'], {'no AI keyword match': 1})

    def test_a_document_that_cannot_be_fetched_is_told_once(self):
        for error, cause in ((urllib.error.HTTPError('https://example.test/doc', 403, 'Forbidden', {}, None), 'source HTTP status 403'),
                             (UnicodeDecodeError('utf-8', b'\xff', 0, 1, 'invalid'), 'source response is not UTF-8')):
            sw.save_store({})
            self.capture.side_effect = error
            with self.subTest(cause=cause):
                told = self.evenings(10)
                self.assertEqual(told, [(0, [])] * 2 + [(1, [self.named(cause)])] + [(0, [])] * 7)

    def test_a_document_for_a_person_is_named_when_it_is_set_aside(self):
        error = 'document exceeds model input budget; manual review required'
        self.model.side_effect = sw.ModelCallError(error)
        waits = (1, ['1 document(s) wait for a reading by a person.'])
        told = self.evenings(4)
        self.assertEqual(told, [waits, waits, (1, [self.named(error)]), (0, [])])

    def test_what_only_a_person_can_settle_fails(self):
        self.model.side_effect = sw.ModelCallError('document exceeds model input budget; manual review required')
        code, lines = self.run_command()
        self.assertEqual(code, 1)
        self.assertIn('FOR A PERSON: 1 document(s) wait for a reading by a person.', lines)
        self.assertFalse([x for x in lines if 'tried again' in x])

    def test_local_packs_and_unshown_notices_fail(self):
        with patch.object(sw, 'sweep_local_regulations_packs', side_effect=OSError('unavailable')):
            code, lines = self.run_command()
        self.assertEqual(code, 1)
        self.assertIn('FOR A PERSON: The local rule packs could not be checked (OSError).', lines)
        self.notify.return_value = False
        self.fetch.return_value = fixtures.feed(2)
        code, lines = self.run_command()
        self.assertEqual(code, 1)
        self.assertTrue(any('of a possible new duty could not be shown' in x for x in lines))

    def test_an_error_of_the_program_itself_still_fails(self):
        with patch.object(sw, 'save_alerts', side_effect=OSError('fixture storage failure')):
            with self.assertRaises(OSError):
                self.run_command()

    def test_the_program_itself_ends_with_the_status_the_timer_reads(self):
        """Started as the timer starts it, in a folder of its own, with every way to the network and the desktop closed: no
        source has ever answered there, so it is a person's work."""
        with tempfile.TemporaryDirectory() as folder:
            place = Path(folder) / 'board'
            place.mkdir()
            for file in Path(sw.__file__).parent.glob('*.py'):
                if file.name != 'build.py':
                    shutil.copy(file, place)
            env = {k: v for k, v in os.environ.items() if k not in ('DISPLAY', 'WAYLAND_DISPLAY') and not k.lower().endswith('_proxy')}
            done = subprocess.run([sys.executable, '-B', 'sovereign_watch.py', '--sweep'], cwd=place, capture_output=True, text=True, timeout=60,
                                  env={**env, 'https_proxy': 'http://127.0.0.1:9', 'http_proxy': 'http://127.0.0.1:9',
                                       'OLLAMA_HOST': 'http://127.0.0.1:9'})
            self.assertEqual(done.returncode, 1, done.stderr)
            self.assertIn('has never given a good answer', done.stdout)
            self.assertNotIn('Traceback', done.stderr)

    def test_the_trade_commission_is_noted_as_refusing_and_no_other_source_is(self):
        self.stack.close()  # the real list of sources
        noted = {t['id'] for t in sw.REGULATORY_TARGETS if t.get('refuses_us')}
        self.assertEqual(noted, {'ftc_press_releases'})


if __name__ == '__main__':
    unittest.main()
