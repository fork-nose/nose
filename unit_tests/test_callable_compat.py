import sys
import tokenize
import types
import unittest
from io import StringIO

import nose.case
import nose.failure
from nose.exc import SkipTest
from nose.inspector import Expander
from nose.loader import TestLoader
from nose.plugins.attrib import AttributeSelector
from nose.plugins.collect import TestSuite as CollectSuite
from nose.suite import ContextSuiteFactory, LazySuite


class TestCallableCompatibility(unittest.TestCase):

    def test_case_accepts_callable_and_rejects_non_callable(self):
        test = lambda result: None
        self.assertTrue(nose.case.Test(test).test is test)
        self.assertRaises(TypeError, nose.case.Test, None)

    def test_case_accepts_virtual_callable_like_original_wheel(self):
        if sys.version_info < (3,):
            raise SkipTest('virtual Callable registration requires Python 3')
        from collections.abc import Callable

        class VirtualCallable(object):
            pass

        Callable.register(VirtualCallable)
        test = VirtualCallable()
        self.assertFalse(callable(test))
        self.assertTrue(nose.case.Test(test).test is test)

    def test_inspector_expands_local_values(self):
        self.check_expansion({'func': lambda value: value, 'value': 3}, {})

    def test_inspector_expands_global_values(self):
        self.check_expansion({}, {'func': lambda value: value, 'value': 3})

    def check_expansion(self, local_values, global_values):
        expander = Expander(local_values, global_values)
        for token in tokenize.generate_tokens(StringIO(u'func(value)').readline):
            expander(*token)
        self.assertEqual(expander.expanded_source.strip(), 'func(3)')

    def test_loader_resolves_generated_function_and_name(self):
        calls = []

        def check(value):
            calls.append(value)

        module = types.ModuleType('generated_tests')
        module.check = check

        def generate():
            yield check, 1
            yield 'check', 2

        loader = TestLoader()
        loader.suiteClass = lambda tests, **kwargs: tests
        tests = list(loader.loadTestsFromGenerator(generate, module)())
        for test in tests:
            if isinstance(test, nose.failure.Failure):
                test.runTest()
        self.assertEqual(len(tests), 2)
        self.assertTrue(all(isinstance(test, nose.case.FunctionTestCase)
                            for test in tests))
        result = unittest.TestResult()
        for test in tests:
            test(result)
        self.assertTrue(result.wasSuccessful())
        self.assertEqual(calls, [1, 2])

    def test_loader_resolves_generated_methods_and_function(self):
        calls = []

        def inline(value):
            calls.append(value)

        class Generated(object):
            def check(self, value):
                calls.append(value)

            def generate(self):
                yield self.check, 1
                yield 'check', 2
                yield inline, 3

        loader = TestLoader()
        loader.suiteClass = lambda tests, **kwargs: tests
        tests = list(loader.loadTestsFromGeneratorMethod(
            Generated.generate, Generated)())
        for test in tests:
            if isinstance(test, nose.failure.Failure):
                test.runTest()
        self.assertEqual(len(tests), 3)
        self.assertTrue(all(isinstance(test, nose.case.MethodTestCase)
                            for test in tests))
        result = unittest.TestResult()
        for test in tests:
            test(result)
        self.assertTrue(result.wasSuccessful())
        self.assertEqual(calls, [1, 2, 3])

    def test_lazy_suite_handles_generator_and_existing_suite(self):
        test = unittest.FunctionTestCase(lambda: None)
        lazy = LazySuite(lambda: iter([test]))
        self.assertEqual(list(lazy), [test])
        suite = unittest.TestSuite([test])
        self.assertEqual(list(LazySuite(suite)), [suite])

    def test_context_factory_finds_callable_and_iterable_contexts(self):
        factory = ContextSuiteFactory()
        self.assertEqual(factory.findContext(lambda: []), None)

        class WithContext(object):
            context = 'context'

        self.assertEqual(factory.findContext([WithContext()]), 'context')

    def test_context_factory_wraps_iterables_but_not_callables(self):
        factory = ContextSuiteFactory()
        generator = lambda: []
        self.assertTrue(factory.wrapTests(generator) is generator)
        test = unittest.FunctionTestCase(lambda: None)
        wrapped = factory.wrapTests([test])
        self.assertTrue(isinstance(wrapped[0], nose.case.Test))
        self.assertTrue(wrapped[0].test is test)

    def test_attribute_selector_handles_predicates_and_values(self):
        def target():
            pass

        target.enabled = True
        selector = AttributeSelector()
        selector.attribs = [[('enabled', lambda key, method, cls: getattr(method, key))]]
        self.assertEqual(selector.validateAttrib(target), None)
        selector.attribs = [[('enabled', False)]]
        self.assertEqual(selector.validateAttrib(target), False)

    def test_collect_suite_expands_lazy_tests(self):
        test = unittest.FunctionTestCase(lambda: None)
        suite = CollectSuite(lambda: [test])
        collected = list(suite)
        self.assertEqual(len(collected), 1)
        self.assertTrue(isinstance(collected[0], nose.case.Test))
        self.assertTrue(collected[0].test is test)


if __name__ == '__main__':
    unittest.main()
