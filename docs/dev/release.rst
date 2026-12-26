#################
Release procedure
#################

This page gives an overview of how Documenteer releases are made.
This information is only useful for maintainers.

Documenteer's releases are largely automated through GitHub Actions (see the ``.github/workflows/ci.yaml`` file for details).
When a GitHub release is published for a semantic version tag, `Documenteer is released to PyPI`_ with that version, once a maintainer approves the upload.
Similarly, documentation is built and pushed for each version (see https://documenteer.lsst.io/v/index.html).

.. _`Documenteer is released to PyPI`: https://pypi.org/project/documenteer/

.. _regular-release:

Regular releases
================

Regular releases happen from the ``main`` branch after changes have been merged.
From the ``main`` branch you can release a new major version (``X.0.0``), a new minor version of the current major version (``X.Y.0``), or a new patch of the current major-minor version (``X.Y.Z``).
See :ref:`backport-release` to patch an earlier major-minor version.

Release tags are semantic version identifiers following the :pep:`440` specification.

1. Change log and documentation
-------------------------------

Each PR should include updates to the change log.
If the change log or documentation needs additional updates, now is the time to make those changes through the regular branch-and-PR development method against the ``main`` branch.

In particular, replace the "Unreleased" section headline with the semantic version and date.
See :ref:`dev-change-log` in the *Developer guide* for details.

2. Publish a GitHub release
---------------------------

On GitHub, draft a new release from the repository's :guilabel:`Releases` page.
Enter the semantic version, ``X.Y.Z``, as a new tag, choose the ``main`` branch as the target, and publish the release.
Publishing the release creates the tag at the HEAD of the ``main`` branch.

The tag **must** follow the :pep:`440` specification since Documenteer uses setuptools_scm_ to set version metadata based on Git tags.
In particular, **don't** prefix the tag with ``v``.

.. _setuptools_scm: https://github.com/pypa/setuptools-scm

.. important::

   Version tags are protected: once a tag exists it can't be moved or deleted, and the tag and assets of a published release can't be changed (the release's title and notes can still be edited).
   If a tag is created in error, the remedy is to release the next version.

3. Approve the upload to PyPI
-----------------------------

Publishing the release runs the ``CI`` workflow for the tag.
The workflow builds the package and the documentation, and the ``Upload release to PyPI`` job then waits for a maintainer to approve its deployment to the ``pypi`` environment.
Review and approve the deployment from the workflow run's page.

Once approved, the job uploads the package that the ``Test PyPI package build`` job built to PyPI, together with its attestations.
The ``Upload docs`` job uploads the documentation for the version to https://documenteer.lsst.io.

.. _backport-release:

Backport releases
=================

The regular release procedure works from the main line of development on the ``main`` Git branch.
To create a release that patches an earlier major or minor version, you need to release from a **release branch.**

Creating a release branch
-------------------------

Release branches are named after the major and minor components of the version string: ``X.Y``.
If the release branch doesn't already exist, check out the latest patch for that major-minor version:

.. code-block:: sh

   git checkout X.Y.Z
   git checkout -b X.Y
   git push -u

Developing on a release branch
------------------------------

Once a release branch exists, it becomes the "main" branch for patches of that major-minor version.
Pull requests should be based on, and merged into, the release branch.

If the development on the release branch is a backport of commits on the ``main`` branch, use ``git cherry-pick`` to copy those commits into a new pull request against the release branch.

Releasing from a release branch
-------------------------------

Releases from a release branch are equivalent to :ref:`regular releases <regular-release>`, except that the release branch takes the role of the ``main`` branch.
