import unittest

import numpy as np

from projection import approach, surface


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


if __name__ == '__main__':
    unittest.main()
