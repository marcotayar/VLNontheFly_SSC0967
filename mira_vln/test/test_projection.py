import unittest
import json

import numpy as np

from projection import approach, surface, decision, parse_region_response


K = (120, 0, 60, 0, 120, 45, 0, 0, 1)


class LidarProjection(unittest.TestCase):
    def test_occluded_and_repeated_pixels_do_not_count_as_support(self):
        points = np.array([[0., 0., 2.], [0., 0., .1], [.1, 0., 2.], [.1, 0., 2.]])
        self.assertIsNone(surface(points, np.zeros(3), np.eye(3), K, 120, 90, 4, .25, 4., 2))

    def test_point_is_in_world_not_camera_coordinates(self):
        origin = np.array([5., -1., 1.])
        camera = origin + [.2, 0, -.03]
        axes = np.array([[0., 0., 1.], [-1., 0., 0.], [0., -1., 0.]])
        points = np.array([camera + [2., 0., 0.], camera + [-1., 0., 0.], camera + [2., 1., 0.]])
        target = surface(points, camera, axes, K, 120, 90, 4, .25, 4., 1)
        np.testing.assert_allclose(target, points[0])
        np.testing.assert_allclose(approach(origin, target, .8, 1.5), [6.4, -1., 1.])


class RegionResponses(unittest.TestCase):
    def payload(self, text):
        return json.dumps({'text': text, 'prompt_mode': 'region', 'stamp_sec': 1,
                           'stamp_nanosec': 0, 'frame_id': 'camera',
                           'image_width': 640, 'image_height': 480})

    def test_plain_fenced_string_and_center_alias(self):
        responses = [
            '{"region":"CENTER","confidence":0.8}',
            '```json\n{"region":"CENTER","confidence":"0.8"}\n```',
            '```\n{"region":"MIDDLE-CENTER","confidence":0.8}\n```',
        ]
        for response in responses:
            self.assertEqual(decision(self.payload(response), 0.5)[-1], 4)

    def test_unsafe_or_ambiguous_answers_rejected(self):
        responses = [
            '{"region":"CENTER","confidence":0.4}',
            '{"region":"NONE","confidence":0}',
            '{"region":"CENTER","confidence":true}',
            '{"region":"CENTER","confidence":NaN}',
            '{"region":"CENTER","confidence":"2"}',
            '{"region":"CENTER","region":"TOP-LEFT","confidence":0.8}',
            'text {"region":"CENTER","confidence":0.8}',
            '{"region":"CENTER","confidence":0.8} {"region":"TOP-LEFT","confidence":0.9}',
        ]
        for response in responses:
            self.assertIsNone(decision(self.payload(response), 0.5), response)
        self.assertIsNotNone(parse_region_response('{"region":"NONE","confidence":0}'))

    def test_timestamp_validation_still_applies(self):
        payload = json.loads(self.payload('{"region":"CENTER","confidence":0.8}'))
        payload['stamp_nanosec'] = 1000000000
        self.assertIsNone(decision(json.dumps(payload), 0.5))


if __name__ == '__main__':
    unittest.main()
