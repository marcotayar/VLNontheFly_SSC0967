import unittest
import numpy as np
from geometry import depth_to_world, quaternion_matrix


class GeometryTest(unittest.TestCase):
    def test_optical_to_body_and_world_translation(self):
        depth=np.array([[2.]],dtype=np.float32)
        k=[1.,0.,0.,0.,1.,0.,0.,0.,1.]
        out=depth_to_world(depth,k,[10,20,30],[0,0,0,1],[.1,0,0],[-.5,.5,-.5,.5],stride=1)
        np.testing.assert_allclose(out,[[12.1,20,30]],atol=1e-5)

    def test_invalid_depth_filtered(self):
        depth=np.array([[float('nan'), 0.1],[7.,1.]],dtype=np.float32)
        out=depth_to_world(depth,[1,0,0,0,1,0,0,0,1],[0,0,0],[0,0,0,1],[0,0,0],[0,0,0,1],stride=1)
        np.testing.assert_allclose(out,[[1,1,1]])

    def test_invalid_quaternion_rejected(self):
        with self.assertRaises(ValueError): quaternion_matrix([0,0,0,0])

if __name__=='__main__':unittest.main()
