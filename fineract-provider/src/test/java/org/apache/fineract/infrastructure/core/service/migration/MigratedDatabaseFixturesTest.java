/**
 * Licensed to the Apache Software Foundation (ASF) under one
 * or more contributor license agreements. See the NOTICE file
 * distributed with this work for additional information
 * regarding copyright ownership. The ASF licenses this file
 * to you under the Apache License, Version 2.0 (the
 * "License"); you may not use this file except in compliance
 * with the License. You may obtain a copy of the License at
 *
 * http://www.apache.org/licenses/LICENSE-2.0
 *
 * Unless required by applicable law or agreed to in writing,
 * software distributed under the License is distributed on an
 * "AS IS" BASIS, WITHOUT WARRANTIES OR CONDITIONS OF ANY
 * KIND, either express or implied. See the License for the
 * specific language governing permissions and limitations
 * under the License.
 */
package org.apache.fineract.infrastructure.core.service.migration;

import static org.assertj.core.api.Assertions.assertThat;

import java.io.IOException;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;
import java.util.zip.GZIPInputStream;
import org.junit.jupiter.api.Test;

class MigratedDatabaseFixturesTest {

    @Test
    void shouldProvideMigratedTenantStoreDumpFixture() throws IOException {
        String sql = readGzipResource("/db/fixtures/fineract_tenants.sql.gz");

        assertThat(sql).contains("CREATE TABLE `DATABASECHANGELOG`").contains("CREATE TABLE `tenants`")
                .contains("INSERT INTO `DATABASECHANGELOG`").contains("'default'");
    }

    @Test
    void shouldProvideMigratedTenantDatabaseDumpFixture() throws IOException {
        String sql = readGzipResource("/db/fixtures/fineract_default.sql.gz");

        assertThat(sql).contains("CREATE TABLE `DATABASECHANGELOG`").contains("CREATE TABLE `m_office`")
                .contains("INSERT INTO `DATABASECHANGELOG`");
    }

    private String readGzipResource(String path) throws IOException {
        try (InputStream raw = getClass().getResourceAsStream(path)) {
            assertThat(raw).as("fixture resource %s", path).isNotNull();
            try (GZIPInputStream gzip = new GZIPInputStream(raw)) {
                return new String(gzip.readAllBytes(), StandardCharsets.UTF_8);
            }
        }
    }
}
